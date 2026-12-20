from __future__ import annotations

from pydantic import BaseModel, EmailStr


class SignUpIn(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    remember_me: bool = False


class UserOut(BaseModel):
    id: int
    email: EmailStr
    first_name: str | None = None
    last_name: str | None = None
    role: str = "operator"
    org_id: int | None = None
    org_name: str | None = None
    org_slug: str | None = None
    default_project_id: int | None = None
    default_project_name: str | None = None
    default_project_slug: str | None = None


class AuthOut(BaseModel):
    user: UserOut
