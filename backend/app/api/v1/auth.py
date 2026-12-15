from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.session import get_db
from app.middleware.rate_limit import enforce_auth_rate_limit
from app.models.identity import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordResetResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    UserUpdateRequest,
)
from app.services import auth_service
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/auth", tags=["authentication"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserResponse:
    user = auth_service.register_user(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        ip_address=_client_ip(request),
    )
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    _, access_token, refresh_token, expires_in = auth_service.authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        ip_address=_client_ip(request),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def refresh_tokens(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    access_token, new_refresh, expires_in = auth_service.rotate_refresh_token(
        db,
        raw_refresh_token=payload.refresh_token,
        ip_address=_client_ip(request),
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        expires_in=expires_in,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    auth_service.logout_user(
        db,
        raw_refresh_token=payload.refresh_token,
        actor_user=current_user,
        ip_address=_client_ip(request),
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    current_user.full_name = payload.full_name.strip()
    record_audit_event(
        db,
        action="user.profile_update",
        resource_type="user",
        resource_id=str(current_user.id),
        organization_id=None,
        actor_user_id=current_user.id,
        ip_address=_client_ip(request),
    )
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.post(
    "/password-reset/request",
    response_model=PasswordResetResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PasswordResetResponse:
    token = auth_service.create_password_reset_token(
        db,
        email=payload.email,
        ip_address=_client_ip(request),
    )
    dev_token = token if get_settings().APP_ENV == "development" else None
    return PasswordResetResponse(
        message="If an account matches that email, password reset instructions have been generated.",
        reset_token=dev_token,
    )


@router.post(
    "/password-reset/confirm",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    auth_service.confirm_password_reset(
        db,
        reset_token=payload.reset_token,
        new_password=payload.new_password,
        ip_address=_client_ip(request),
    )
    return {"message": "Password has been reset successfully."}
