from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, SettingsDep
from app.application.schemas.identity import LoginRequest, RefreshRequest, TokenPair, UserRead
from app.application.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Autenticazione"])


@router.post("/login", response_model=TokenPair, summary="Login LDAP/AD o locale; restituisce JWT")
def login(body: LoginRequest, db: DbSession, settings: SettingsDep):
    _, access, refresh = AuthService(db, settings).login(body.username, body.password)
    return TokenPair(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenPair)
def refresh(body: RefreshRequest, db: DbSession, settings: SettingsDep):
    access, refresh_token = AuthService(db, settings).refresh(body.refresh_token)
    return TokenPair(access_token=access, refresh_token=refresh_token)


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return UserRead.from_model(user)
