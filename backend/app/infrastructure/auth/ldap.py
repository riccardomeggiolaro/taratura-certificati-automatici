"""Autenticazione LDAP / Active Directory con ldap3."""
from __future__ import annotations

import logging
import ssl
from dataclasses import dataclass, field

from ldap3 import ALL, SUBTREE, Connection, Server, Tls
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars

from app.core.config import Settings

log = logging.getLogger(__name__)


@dataclass
class LdapUser:
    username: str
    display_name: str
    email: str | None
    groups: list[str] = field(default_factory=list)


class LdapAuthenticator:
    def __init__(self, settings: Settings) -> None:
        self.s = settings

    def _server(self) -> Server:
        tls = None
        if self.s.ldap_server.startswith("ldaps://"):
            tls = Tls(validate=ssl.CERT_REQUIRED, ca_certs_file=self.s.ldap_ca_cert_file)
        return Server(self.s.ldap_server, get_info=ALL, tls=tls, connect_timeout=5)

    def authenticate(self, username: str, password: str) -> LdapUser | None:
        """Bind con le credenziali dell'utente (UPN) e lettura attributi/gruppi."""
        if not password:
            return None  # evita bind anonimo "riuscito" con password vuota
        upn = username if "@" in username else f"{username}@{self.s.ldap_upn_suffix}"
        try:
            conn = Connection(self._server(), user=upn, password=password, auto_bind=True, read_only=True)
        except LDAPException as exc:
            log.info("LDAP bind fallito per %s: %s", username, exc)
            return None
        try:
            sam = escape_filter_chars(username.split("@")[0])
            conn.search(self.s.ldap_base_dn, self.s.ldap_user_filter.format(username=sam), SUBTREE,
                        attributes=["displayName", "mail", "memberOf", "sAMAccountName"])
            if not conn.entries:
                return None
            e = conn.entries[0]
            return LdapUser(
                username=str(e.sAMAccountName).lower(),
                display_name=str(e.displayName) if e.displayName else username,
                email=str(e.mail) if e.mail else None,
                groups=[str(g) for g in (e.memberOf.values if e.memberOf else [])],
            )
        finally:
            conn.unbind()
