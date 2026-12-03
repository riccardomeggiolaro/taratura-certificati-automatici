import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select

from app.api.deps import DbSession, SettingsDep, require
from app.application.schemas.identity import LdapMappingIn, RoleIn, RoleRead, UserCreate, UserRead, UserUpdate
from app.application.services.auth import AuthService
from app.core.permissions import P
from app.core.security import hash_password
from app.domain.common.errors import BusinessRuleError, ConflictError, NotFoundError
from app.infrastructure.db.models import LdapGroupMapping, Permission, Role, User

router = APIRouter(tags=["Utenti, ruoli e permessi"], dependencies=[Depends(require(P.USERS_MANAGE))])
Admin = Annotated[User, Depends(require(P.USERS_MANAGE))]


@router.get("/permissions")
def list_permissions(db: DbSession):
    return [{"code": p.code, "description": p.description} for p in db.scalars(select(Permission).order_by(Permission.code))]


@router.get("/roles", response_model=list[RoleRead])
def list_roles(db: DbSession):
    return [RoleRead.from_model(r) for r in db.scalars(select(Role).order_by(Role.code))]


def _perms(db, codes: list[str]) -> list[Permission]:  # noqa: ANN001
    perms = list(db.scalars(select(Permission).where(Permission.code.in_(codes))))
    if len(perms) != len(set(codes)):
        raise BusinessRuleError("Permessi inesistenti nella richiesta")
    return perms


@router.post("/roles", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(body: RoleIn, db: DbSession):
    if db.scalar(select(Role).where(Role.code == body.code)):
        raise ConflictError("Codice ruolo già esistente")
    role = Role(code=body.code, name=body.name, description=body.description, is_system=False,
                permissions=_perms(db, body.permissions))
    db.add(role)
    db.flush()
    return RoleRead.from_model(role)


@router.put("/roles/{role_id}", response_model=RoleRead)
def update_role(role_id: uuid.UUID, body: RoleIn, db: DbSession):
    role = db.get(Role, role_id)
    if role is None:
        raise NotFoundError("Ruolo non trovato")
    if role.code == "admin" and P.USERS_MANAGE not in body.permissions:
        raise BusinessRuleError("Il ruolo admin deve mantenere users:manage")
    role.name, role.description, role.permissions = body.name, body.description, _perms(db, body.permissions)
    db.flush()
    return RoleRead.from_model(role)


@router.get("/users", response_model=list[UserRead])
def list_users(db: DbSession):
    return [UserRead.from_model(u) for u in db.scalars(select(User).where(User.deleted_at.is_(None)).order_by(User.username))]


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, db: DbSession, settings: SettingsDep):
    if body.auth_source == "local" and not body.password:
        raise BusinessRuleError("Password obbligatoria per utenti locali")
    if db.scalar(select(User).where(User.username == body.username.lower())):
        raise ConflictError("Username già esistente")
    user = User(username=body.username.lower(), display_name=body.display_name, email=body.email,
                auth_source=body.auth_source, is_active=True,
                password_hash=hash_password(body.password) if body.password else None,
                roles=AuthService(db, settings).roles_by_codes(body.roles))
    db.add(user)
    db.flush()
    return UserRead.from_model(user)


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(user_id: uuid.UUID, body: UserUpdate, db: DbSession, settings: SettingsDep, admin: Admin):
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Utente non trovato")
    if user.version != body.version:
        raise ConflictError("Utente modificato da altri", code="stale_version")
    if user.id == admin.id and body.is_active is False:
        raise BusinessRuleError("Non è possibile disattivare il proprio utente")
    for f in ("display_name", "email", "is_active"):
        if getattr(body, f) is not None:
            setattr(user, f, getattr(body, f))
    if body.roles is not None:
        user.roles = AuthService(db, settings).roles_by_codes(body.roles)
    if body.password:
        if user.auth_source != "local":
            raise BusinessRuleError("La password degli utenti LDAP è gestita in Active Directory")
        user.password_hash = hash_password(body.password)
    db.flush()
    return UserRead.from_model(user)


@router.get("/ldap-mappings")
def list_mappings(db: DbSession):
    return [{"id": str(x.id), "group_dn": x.group_dn, "role": x.role.code} for x in db.scalars(select(LdapGroupMapping))]


@router.post("/ldap-mappings", status_code=status.HTTP_201_CREATED)
def create_mapping(body: LdapMappingIn, db: DbSession):
    role = db.scalar(select(Role).where(Role.code == body.role_code))
    if role is None:
        raise NotFoundError("Ruolo non trovato")
    mp = LdapGroupMapping(group_dn=body.group_dn, role_id=role.id)
    db.add(mp)
    db.flush()
    return {"id": str(mp.id), "group_dn": mp.group_dn, "role": role.code}


@router.delete("/ldap-mappings/{mapping_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_mapping(mapping_id: uuid.UUID, db: DbSession):
    mp = db.get(LdapGroupMapping, mapping_id)
    if mp is None:
        raise NotFoundError("Mappatura non trovata")
    db.delete(mp)
