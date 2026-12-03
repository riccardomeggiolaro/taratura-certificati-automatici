import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from .common import Schema


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class RoleRead(Schema):
    id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    is_system: bool
    permissions: list[str] = []

    @classmethod
    def from_model(cls, role) -> "RoleRead":  # noqa: ANN001
        return cls(id=role.id, code=role.code, name=role.name, description=role.description,
                   is_system=role.is_system, permissions=sorted(p.code for p in role.permissions))


class RoleIn(Schema):
    code: str = Field(pattern=r"^[a-z0-9_]{2,50}$")
    name: str
    description: str | None = None
    permissions: list[str] = []


class UserRead(Schema):
    id: uuid.UUID
    username: str
    display_name: str
    email: str | None
    auth_source: str
    is_active: bool
    last_login_at: datetime | None
    version: int
    roles: list[str] = []
    permissions: list[str] = []

    @classmethod
    def from_model(cls, u) -> "UserRead":  # noqa: ANN001
        return cls(id=u.id, username=u.username, display_name=u.display_name, email=u.email,
                   auth_source=u.auth_source, is_active=u.is_active, last_login_at=u.last_login_at,
                   version=u.version, roles=sorted(r.code for r in u.roles),
                   permissions=sorted(u.permission_codes))


class UserCreate(Schema):
    username: str
    display_name: str
    email: str | None = None
    auth_source: str = Field("ldap", pattern="^(ldap|local)$")
    password: str | None = Field(None, min_length=10)
    roles: list[str] = []


class UserUpdate(Schema):
    version: int
    display_name: str | None = None
    email: str | None = None
    is_active: bool | None = None
    roles: list[str] | None = None
    password: str | None = Field(None, min_length=10)


class LdapMappingIn(Schema):
    group_dn: str
    role_code: str


class AuditEntry(Schema):
    id: int
    occurred_at: datetime
    username: str | None
    client_ip: str | None
    request_id: str | None
    table_name: str
    record_id: str
    action: str
    field_name: str | None
    old_value: str | None
    new_value: str | None
