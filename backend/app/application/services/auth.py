
import uuid
from dataclasses import replace
from datetime import UTC, datetime

import jwt
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.context import get_context, set_context
from app.core.security import create_token, decode_token, verify_password
from app.domain.common.errors import DomainError
from app.infrastructure.auth.ldap import LdapAuthenticator
from app.infrastructure.db.models import LdapGroupMapping, Role, User


class AuthenticationError(DomainError):
    status_code = 401


class AuthService:
    def __init__(self, session: Session, settings: Settings, ldap: LdapAuthenticator | None = None) -> None:
        self.session = session
        self.settings = settings
        self.ldap = ldap or LdapAuthenticator(settings)

    def _user_by_username(self, username: str) -> User | None:
        return self.session.scalar(select(User).where(User.username == username.lower(), User.deleted_at.is_(None)))

    def login(self, username: str, password: str) -> tuple[User, str, str]:
        username = username.strip().lower()
        user = self._user_by_username(username)

        if user is not None and user.auth_source == "local":
            if not self.settings.local_auth_enabled or not verify_password(password, user.password_hash):
                raise AuthenticationError("Credenziali non valide")
        elif self.settings.ldap_enabled:
            ldap_user = self.ldap.authenticate(username, password)
            if ldap_user is None:
                raise AuthenticationError("Credenziali non valide")
            user = self._sync_ldap_user(user, ldap_user)
        else:
            raise AuthenticationError("Credenziali non valide")

        if not user.is_active:
            raise AuthenticationError("Utente disabilitato")
        # l'utente autenticato diventa l'autore delle modifiche di questa transazione (audit)
        set_context(replace(get_context(), user_id=str(user.id), username=user.username))
        self.session.execute(text("SELECT set_config('app.user_id', :u, true), set_config('app.username', :n, true)"),
                             {"u": str(user.id), "n": user.username})
        user.last_login_at = datetime.now(UTC)
        self.session.flush()
        return user, *self._tokens(user)

    def _sync_ldap_user(self, user: User | None, ldap_user) -> User:  # noqa: ANN001
        """Crea/aggiorna l'utente e allinea i ruoli ai gruppi AD mappati."""
        if user is None:
            user = User(username=ldap_user.username, display_name=ldap_user.display_name,
                        email=ldap_user.email, auth_source="ldap", is_active=True)
            self.session.add(user)
        else:
            user.display_name = ldap_user.display_name
            user.email = ldap_user.email
        groups = {g.lower() for g in ldap_user.groups}
        mappings = self.session.scalars(select(LdapGroupMapping)).all()
        mapped_roles = [m.role for m in mappings if m.group_dn.lower() in groups]
        if mappings:  # se non esistono mappature, i ruoli sono gestiti manualmente
            user.roles = mapped_roles
        self.session.flush()
        return user

    def refresh(self, refresh_token: str) -> tuple[str, str]:
        try:
            payload = decode_token(refresh_token, "refresh")
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Refresh token non valido") from exc
        user = self.session.get(User, uuid.UUID(payload["sub"]))
        if user is None or not user.is_active or user.deleted_at is not None:
            raise AuthenticationError("Utente non valido")
        return self._tokens(user)

    @staticmethod
    def _tokens(user: User) -> tuple[str, str]:
        extra = {"username": user.username}
        return create_token(str(user.id), "access", extra), create_token(str(user.id), "refresh", extra)

    def roles_by_codes(self, codes: list[str]) -> list[Role]:
        roles = list(self.session.scalars(select(Role).where(Role.code.in_(codes))))
        missing = set(codes) - {r.code for r in roles}
        if missing:
            raise DomainError(f"Ruoli inesistenti: {', '.join(sorted(missing))}")
        return roles
