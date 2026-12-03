"""账号相关请求 / 响应模型。"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.user import UserRole, UserStatus

T = TypeVar("T")

_USERNAME_RE = re.compile(r"^[\w.\u4e00-\u9fff-]{3,64}$")
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _password_bytes_ok(value: str) -> bool:
    return len(value.encode("utf-8")) <= 72  # bcrypt 上限


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: T | None = None


class RegisterRequest(BaseModel):
    uid: str = Field(min_length=3, max_length=64, description="登录 UID，注册后不可修改")
    username: str | None = Field(default=None, max_length=64, description="展示用户名，留空则与 UID 相同")
    password: str = Field(min_length=8, max_length=72, description="至少 8 位")
    email: str | None = Field(default=None, max_length=255)
    # 公开注册只允许教师 / 学生；admin 是内部运维角色，只能由脚本创建
    role: UserRole = Field(default=UserRole.STUDENT, description="student 学生 / teacher 教师")
    job: str | None = Field(default=None, max_length=64, description="职业 / 岗位")

    @field_validator("uid")
    @classmethod
    def check_uid(cls, value: str) -> str:
        if not _USERNAME_RE.match(value):
            raise ValueError("UID 只允许字母、数字、下划线、点、横线或中文，长度 3-64")
        return value.strip()

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str | None) -> str | None:
        return value.strip() if value else value

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str | None) -> str | None:
        if value and not _EMAIL_RE.match(value):
            raise ValueError("邮箱格式不正确")
        return value.strip().lower() if value else value

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        if not _password_bytes_ok(value):
            raise ValueError("密码字节数不能超过 72")
        return value

    @field_validator("role")
    @classmethod
    def check_role(cls, value: UserRole) -> UserRole:
        if value not in (UserRole.STUDENT, UserRole.TEACHER):
            raise ValueError("注册角色仅支持学生或教师")
        return value

    @field_validator("job")
    @classmethod
    def check_job(cls, value: str | None) -> str | None:
        return value.strip() if value else value


class LoginRequest(BaseModel):
    uid: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    """既支持带 Bearer Token 的已登录改密，也支持登录页用「用户名 + 原密码」自助改密。"""

    uid: str | None = Field(default=None, max_length=64, description="未登录自助改密时的登录 UID")
    old_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        if not _password_bytes_ok(value):
            raise ValueError("密码字节数不能超过 72")
        return value


class ProfileUpdateRequest(BaseModel):
    """个人资料编辑：只更新传入的字段。"""

    username: str | None = Field(default=None, min_length=1, max_length=64, description="展示用户名，可修改；UID 不可修改")
    avatar: str | None = Field(default=None, max_length=512)
    motto: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    birthday: date | None = None
    gender: Literal["male", "female", "secret"] | None = None

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str | None) -> str | None:
        return value.strip() if value else value

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str | None) -> str | None:
        if value and not _EMAIL_RE.match(value):
            raise ValueError("邮箱格式不正确")
        return value.strip().lower() if value else value


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uid: str
    username: str
    email: str | None
    job: str | None
    avatar: str | None
    motto: str | None
    birthday: date | None
    gender: str | None
    role: UserRole
    status: UserStatus
    last_active_at: datetime
    days_until_reclaim: int | None = Field(default=None, description="距账号被回收剩余天数；已回收为 None")


class AdminReclaimResult(BaseModel):
    scanned: int
    reclaimed: int
    uids: list[str]
