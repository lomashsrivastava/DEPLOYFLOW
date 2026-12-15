import uuid
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


OrgRole = Literal["owner", "admin", "developer", "viewer"]


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=2, max_length=120, pattern=r"^[a-z0-9-]+$")


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    owner_id: uuid.UUID
    created_at: datetime
    role: str | None = None

    model_config = {"from_attributes": True}


class MemberAddRequest(BaseModel):
    email: EmailStr
    role: OrgRole = "developer"


class MemberRoleUpdateRequest(BaseModel):
    role: OrgRole


class OrganizationMemberResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime
