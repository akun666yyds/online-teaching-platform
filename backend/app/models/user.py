"""用户模型与账号生命周期状态。"""
from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Enum, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserRole(str, enum.Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class UserStatus(str, enum.Enum):
    ACTIVE = "active"          # 正常使用
    RECLAIMED = "reclaimed"    # 闲置超期被回收，禁止登录，可恢复
    DISABLED = "disabled"      # 管理员禁用


def _enum_values(enum_cls: type[enum.Enum]) -> list[str]:
    return [member.value for member in enum_cls]


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_status_last_active", "status", "last_active_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    # UID：登录凭证，注册时设定，全系统唯一且不可修改
    uid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    # username：仅用于界面展示的昵称，可修改，不要求唯一
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    job: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="职业 / 岗位")
    avatar: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="头像 URL")
    motto: Mapped[str | None] = mapped_column(String(120), nullable=True, comment="座右铭")
    birthday: Mapped[date | None] = mapped_column(Date, nullable=True, comment="生日")
    gender: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="性别")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, values_callable=_enum_values),
        default=UserRole.STUDENT,
        nullable=False,
    )
    status: Mapped[UserStatus] = mapped_column(
        Enum(UserStatus, native_enum=False, values_callable=_enum_values),
        default=UserStatus.ACTIVE,
        nullable=False,
    )

    # 账号回收核心字段
    last_active_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    reclaimed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # 登录保护 / token 失效
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    owned_classrooms: Mapped[list["Classroom"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        "Classroom", back_populates="owner", cascade="all, delete-orphan"
    )
    classroom_memberships: Mapped[list["ClassroomMember"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        "ClassroomMember", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<User id={self.id} username={self.username!r} status={self.status.value}>"
