"""Authentication endpoints: login, refresh, logout, current user, 2FA."""

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    ResetPasswordRequest,
    TokenPair,
    TwoFACodeRequest,
    TwoFASetupResponse,
    UserOut,
)
from app.services import audit as audit_service
from app.services import auth as auth_service
from app.services import password_reset as password_reset_service
from app.services.auth import AuthError

router = APIRouter(prefix="/auth", tags=["auth"])

_ACCESS_TTL = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


def _client(request: Request) -> tuple[str, str]:
    ua = request.headers.get("user-agent", "")
    ip = request.client.host if request.client else ""
    return ua, ip


def _unauthorized(exc: AuthError) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail={"code": exc.code, "message": exc.detail}
    )


@router.post("/login", response_model=TokenPair)
async def login(body: LoginRequest, request: Request, db: DbSession) -> TokenPair:
    try:
        user = await auth_service.authenticate(db, body.email, body.password, body.totp_code)
    except AuthError as exc:
        raise _unauthorized(exc) from exc
    ua, ip = _client(request)
    access, refresh = await auth_service.issue_token_pair(db, user, user_agent=ua, ip=ip)
    await audit_service.record(
        db,
        "auth.login",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_label=user.email,
    )
    return TokenPair(access_token=access, refresh_token=refresh, expires_in=_ACCESS_TTL)


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshRequest, request: Request, db: DbSession) -> TokenPair:
    ua, ip = _client(request)
    try:
        access, new_refresh = await auth_service.rotate_refresh_token(
            db, body.refresh_token, user_agent=ua, ip=ip
        )
    except AuthError as exc:
        raise _unauthorized(exc) from exc
    return TokenPair(access_token=access, refresh_token=new_refresh, expires_in=_ACCESS_TTL)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(body: RefreshRequest, db: DbSession) -> None:
    await auth_service.revoke_refresh_token(db, body.refresh_token)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(body: ForgotPasswordRequest, db: DbSession) -> dict[str, str]:
    # Tenant comes from the request subdomain (RLS-scoped lookup). Always returns
    # the same generic response so it never reveals whether an account exists.
    await password_reset_service.request_reset(db, body.email)
    return {"detail": "If that account exists, a reset link has been sent."}


@router.post("/reset-password")
async def reset_password(body: ResetPasswordRequest, db: DbSession) -> dict[str, str]:
    try:
        await password_reset_service.confirm_reset(db, body.token, body.new_password)
    except AuthError as exc:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail={"code": exc.code, "message": exc.detail},
        ) from exc
    return {"detail": "Password updated. You can now sign in."}


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut.from_user(user)


@router.post("/change-password", response_model=UserOut)
async def change_password(
    body: ChangePasswordRequest, user: CurrentUser, db: DbSession
) -> UserOut:
    try:
        await auth_service.change_password(db, user, body.current_password, body.new_password)
    except AuthError as exc:
        raise _unauthorized(exc) from exc
    await audit_service.record(
        db,
        "auth.change_password",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_label=user.email,
    )
    return UserOut.from_user(user)


@router.post("/2fa/setup", response_model=TwoFASetupResponse)
async def setup_2fa(user: CurrentUser, db: DbSession) -> TwoFASetupResponse:
    secret, uri = await auth_service.begin_totp_enrollment(db, user)
    return TwoFASetupResponse(secret=secret, otpauth_uri=uri)


@router.post("/2fa/verify", response_model=UserOut)
async def verify_2fa(body: TwoFACodeRequest, user: CurrentUser, db: DbSession) -> UserOut:
    try:
        await auth_service.confirm_totp(db, user, body.code)
    except AuthError as exc:
        raise _unauthorized(exc) from exc
    return UserOut.from_user(user)


@router.post("/2fa/disable", response_model=UserOut)
async def disable_2fa(body: TwoFACodeRequest, user: CurrentUser, db: DbSession) -> UserOut:
    try:
        await auth_service.disable_totp(db, user, body.code)
    except AuthError as exc:
        raise _unauthorized(exc) from exc
    return UserOut.from_user(user)
