import re
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.identity import Organization, OrganizationMember, User
from app.services.audit_service import record_audit_event


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return base or "org"


def list_user_organizations(db: Session, *, user_id: uuid.UUID) -> list[tuple[Organization, str]]:
    rows = (
        db.query(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .filter(OrganizationMember.user_id == user_id)
        .order_by(Organization.created_at.asc())
        .all()
    )
    return [(org, role) for org, role in rows]


def create_organization(
    db: Session,
    *,
    name: str,
    slug: str | None,
    owner: User,
    ip_address: str | None = None,
) -> tuple[Organization, str]:
    candidate_slug = slug or f"{_slugify(name)}-{str(uuid.uuid4())[:6]}"
    existing = db.query(Organization).filter(Organization.slug == candidate_slug).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Organization slug already exists.",
        )

    org = Organization(
        name=name.strip(),
        slug=candidate_slug,
        owner_id=owner.id,
    )
    db.add(org)
    db.flush()

    member = OrganizationMember(
        organization_id=org.id,
        user_id=owner.id,
        role="owner",
    )
    db.add(member)
    record_audit_event(
        db,
        action="organization.create",
        resource_type="organization",
        resource_id=str(org.id),
        organization_id=org.id,
        actor_user_id=owner.id,
        ip_address=ip_address,
        metadata={"name": org.name, "slug": org.slug},
    )
    db.commit()
    db.refresh(org)
    return org, "owner"


def list_members(db: Session, *, organization_id: uuid.UUID) -> list[tuple[OrganizationMember, User]]:
    rows = (
        db.query(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .filter(OrganizationMember.organization_id == organization_id)
        .order_by(OrganizationMember.created_at.asc())
        .all()
    )
    return [(member, user) for member, user in rows]


def add_member(
    db: Session,
    *,
    organization_id: uuid.UUID,
    email: str,
    role: str,
    actor: User,
    actor_role: str,
    ip_address: str | None = None,
) -> tuple[OrganizationMember, User]:
    if role == "owner" and actor_role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an organization owner can assign the owner role.",
        )
    target_user = db.query(User).filter(User.email == email.strip().lower()).first()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User with that email was not found.",
        )
    existing = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == target_user.id,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this organization.",
        )

    member = OrganizationMember(
        organization_id=organization_id,
        user_id=target_user.id,
        role=role,
    )
    db.add(member)
    record_audit_event(
        db,
        action="member.add",
        resource_type="organization_member",
        resource_id=str(target_user.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"role": role, "target_email": target_user.email},
    )
    db.commit()
    db.refresh(member)
    return member, target_user


def update_member_role(
    db: Session,
    *,
    organization_id: uuid.UUID,
    member_id: uuid.UUID,
    new_role: str,
    actor: User,
    actor_role: str,
    ip_address: str | None = None,
) -> tuple[OrganizationMember, User]:
    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == organization_id,
        )
        .first()
    )
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization member not found.",
        )
    if member.user_id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot modify your own organization role.",
        )
    if (member.role == "owner" or new_role == "owner") and actor_role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an organization owner can modify owner roles.",
        )

    old_role = member.role
    member.role = new_role
    target_user = db.get(User, member.user_id)
    record_audit_event(
        db,
        action="member.role_update",
        resource_type="organization_member",
        resource_id=str(member.id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
        metadata={"old_role": old_role, "new_role": new_role},
    )
    db.commit()
    db.refresh(member)
    assert target_user is not None
    return member, target_user


def remove_member(
    db: Session,
    *,
    organization_id: uuid.UUID,
    member_id: uuid.UUID,
    actor: User,
    actor_role: str,
    ip_address: str | None = None,
) -> None:
    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == organization_id,
        )
        .first()
    )
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization member not found.",
        )
    if member.role == "owner" and actor_role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an organization owner can remove an owner.",
        )
    if member.role == "owner":
        owner_count = (
            db.query(OrganizationMember)
            .filter(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.role == "owner",
            )
            .count()
        )
        if owner_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the last owner of an organization.",
            )

    db.delete(member)
    record_audit_event(
        db,
        action="member.remove",
        resource_type="organization_member",
        resource_id=str(member_id),
        organization_id=organization_id,
        actor_user_id=actor.id,
        ip_address=ip_address,
    )
    db.commit()
