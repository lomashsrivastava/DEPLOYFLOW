import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.identity import Organization, OrganizationMember, RefreshToken, User
from app.security.jwt import (
    create_access_token,
    generate_opaque_token,
    hash_token,
)
from app.security.passwords import hash_password, verify_password
from app.services.audit_service import record_audit_event


def _issue_token_pair(
    db: Session,
    user: User,
    *,
    family_id: uuid.UUID | None = None,
    parent_token_id: uuid.UUID | None = None,
) -> tuple[str, str, int]:
    settings = get_settings()
    access_token = create_access_token(
        subject=str(user.id),
        extra_claims={"email": user.email},
    )
    raw_refresh = generate_opaque_token()
    refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        family_id=family_id or uuid.uuid4(),
        parent_token_id=parent_token_id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(refresh_record)
    db.flush()
    return access_token, raw_refresh, settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


def register_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    ip_address: str | None = None,
) -> User:
    normalized_email = email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    # Create a default personal workspace organization for smooth onboarding
    default_slug = f"org-{str(user.id)[:8]}"
    org = Organization(
        name=f"{user.full_name}'s Workspace",
        slug=default_slug,
        owner_id=user.id,
    )
    db.add(org)
    db.flush()

    membership = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role="owner",
    )
    db.add(membership)

    record_audit_event(
        db,
        action="user.register",
        resource_type="user",
        resource_id=str(user.id),
        organization_id=None,
        actor_user_id=user.id,
        ip_address=ip_address,
        metadata={"default_org_id": str(org.id)},
    )
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
) -> tuple[User, str, str, int]:
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None or not verify_password(password, user.password_hash):
        record_audit_event(
            db,
            action="user.login_failed",
            resource_type="user",
            resource_id=str(user.id) if user else None,
            organization_id=None,
            actor_user_id=user.id if user else None,
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled.",
        )

    access_token, refresh_token, expires_in = _issue_token_pair(db, user)
    record_audit_event(
        db,
        action="user.login",
        resource_type="user",
        resource_id=str(user.id),
        organization_id=None,
        actor_user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return user, access_token, refresh_token, expires_in


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    ip_address: str | None = None,
) -> tuple[str, str, int]:
    token_digest = hash_token(raw_refresh_token)
    stored = db.query(RefreshToken).filter(RefreshToken.token_hash == token_digest).first()
    if stored is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    now = datetime.now(timezone.utc)
    # Reuse detection: if already revoked, revoke entire token family
    if stored.revoked_at is not None:
        db.query(RefreshToken).filter(
            RefreshToken.family_id == stored.family_id,
            RefreshToken.revoked_at.is_(None),
        ).update({"revoked_at": now})
        record_audit_event(
            db,
            action="auth.refresh_reuse_detected",
            resource_type="refresh_token",
            resource_id=str(stored.id),
            organization_id=None,
            actor_user_id=stored.user_id,
            ip_address=ip_address,
            metadata={"family_id": str(stored.family_id)},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Session family revoked.",
        )

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        stored.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive.",
        )

    stored.revoked_at = now
    access_token, new_refresh, expires_in = _issue_token_pair(
        db,
        user,
        family_id=stored.family_id,
        parent_token_id=stored.id,
    )
    db.commit()
    return access_token, new_refresh, expires_in


def logout_user(
    db: Session,
    *,
    raw_refresh_token: str,
    actor_user: User,
    ip_address: str | None = None,
) -> None:
    token_digest = hash_token(raw_refresh_token)
    stored = db.query(RefreshToken).filter(RefreshToken.token_hash == token_digest).first()
    if stored is not None and stored.user_id == actor_user.id:
        now = datetime.now(timezone.utc)
        db.query(RefreshToken).filter(
            RefreshToken.family_id == stored.family_id,
            RefreshToken.revoked_at.is_(None),
        ).update({"revoked_at": now})
    record_audit_event(
        db,
        action="user.logout",
        resource_type="user",
        resource_id=str(actor_user.id),
        organization_id=None,
        actor_user_id=actor_user.id,
        ip_address=ip_address,
    )
    db.commit()


def create_password_reset_token(db: Session, *, email: str, ip_address: str | None = None) -> str | None:
    """Create a short-lived signed password reset token without external email dependency."""
    settings = get_settings()
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if user is None or not user.is_active:
        return None
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "type": "password_reset",
            "pwd_fp": hash_token(user.password_hash)[:16],
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    record_audit_event(
        db,
        action="user.password_reset_requested",
        resource_type="user",
        resource_id=str(user.id),
        organization_id=None,
        actor_user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return token


def confirm_password_reset(
    db: Session,
    *,
    reset_token: str,
    new_password: str,
    ip_address: str | None = None,
) -> None:
    settings = get_settings()
    try:
        payload = jwt.decode(
            reset_token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "type", "pwd_fp"]},
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        ) from exc
    if payload.get("type") != "password_reset":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid password reset token type.",
        )

    user = db.get(User, uuid.UUID(str(payload["sub"])))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user for password reset.",
        )
    if hash_token(user.password_hash)[:16] != payload.get("pwd_fp"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token has already been used.",
        )

    user.password_hash = hash_password(new_password)
    now = datetime.now(timezone.utc)
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None),
    ).update({"revoked_at": now})

    record_audit_event(
        db,
        action="user.password_reset_completed",
        resource_type="user",
        resource_id=str(user.id),
        organization_id=None,
        actor_user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
