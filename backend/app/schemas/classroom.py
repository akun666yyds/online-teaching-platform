"""教室、成员与消息模型。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _check_code(value: str | None) -> str | None:
    """口令：6 位数字；空字符串表示取消口令。"""
    if value is None or value == "":
        return value
    if not value.isdigit() or len(value) != 6:
        raise ValueError("口令必须是 6 位数字")
    return value


class ClassroomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    code: str | None = Field(default=None, description="6 位数字口令，留空则公开进入")

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str | None) -> str | None:
        return _check_code(value)


class ClassroomUpdate(BaseModel):
    """name / code 都可选；code 传空字符串表示取消口令。"""

    name: str | None = Field(default=None, min_length=1, max_length=64)
    code: str | None = Field(default=None)

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str | None) -> str | None:
        return _check_code(value)


class JoinRequest(BaseModel):
    code: str | None = Field(default=None, description="6 位数字口令")

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str | None) -> str | None:
        return _check_code(value)


class ChannelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    kind: str = Field(default="text", description="text / voice / whiteboard")

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("频道名称不能为空")
        return value


class ChannelOut(BaseModel):
    id: int
    classroom_id: int
    name: str
    kind: str
    created_at: datetime


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=1000)
    channel_id: int | None = None
    kind: str = Field(default="text", description="text / emoji / image / voice / system")
    meta: dict | None = None


class ClassroomOut(BaseModel):
    id: int
    name: str
    has_code: bool
    code: str | None = Field(default=None, description="仅房主可见")
    owner_id: int
    owner_uid: str
    owner_name: str
    member_count: int
    is_owner: bool
    created_at: datetime


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    uid: str
    username: str
    avatar: str | None
    role_in_room: str
    permission: str = "participant"
    role: str = "student"


class MessageOut(BaseModel):
    id: int
    channel_id: int | None
    user_id: int
    uid: str
    username: str
    avatar: str | None
    kind: str = "text"
    meta: dict | None = None
    content: str
    created_at: datetime


class StrokeIn(BaseModel):
    channel_id: int
    payload: dict = Field(description="tool / color / width / points(归一化坐标)")


class StrokeOut(BaseModel):
    id: int
    channel_id: int
    user_id: int
    uid: str
    username: str
    payload: dict
    created_at: datetime
