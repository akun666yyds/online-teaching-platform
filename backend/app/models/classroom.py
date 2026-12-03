"""教室、频道、成员、消息与白板笔画模型。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (Index("ix_classrooms_owner", "owner_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    # 6 位数字口令，留空表示公开进入
    code: Mapped[str | None] = mapped_column(String(6), nullable=True, comment="6 位数字口令")
    owner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    owner: Mapped["User"] = relationship("User", back_populates="owned_classrooms")  # type: ignore[name-defined]  # noqa: F821
    members: Mapped[list[ClassroomMember]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        "ClassroomMember", back_populates="classroom", cascade="all, delete-orphan"
    )
    channels: Mapped[list[Channel]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        "Channel", back_populates="classroom", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Classroom id={self.id} name={self.name!r} owner_id={self.owner_id}>"


class Channel(Base):
    """会议内多频道：每个频道有独立聊天记录与白板。"""

    __tablename__ = "channels"
    __table_args__ = (
        UniqueConstraint("classroom_id", "name", name="uq_channel_room_name"),
        Index("ix_channel_room", "classroom_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    classroom_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="text")
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    classroom: Mapped[Classroom] = relationship("Classroom", back_populates="channels")


class ClassroomMember(Base):
    """记录用户与教室的关系：教师创建后自动成为房主成员；学生/其他教师加入后记录缓存。"""

    __tablename__ = "classroom_members"
    __table_args__ = (
        UniqueConstraint("classroom_id", "user_id", name="uq_classroom_user"),
        Index("ix_member_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    classroom_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role_in_room: Mapped[str] = mapped_column(String(16), nullable=False, default="member")
    joined_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    classroom: Mapped[Classroom] = relationship("Classroom", back_populates="members")
    user: Mapped["User"] = relationship("User", back_populates="classroom_memberships")  # type: ignore[name-defined]  # noqa: F821


class ClassroomMessage(Base):
    """聊天消息：kind = text / emoji / image / voice / system。meta 存 JSON 扩展信息。"""

    __tablename__ = "classroom_messages"
    __table_args__ = (Index("ix_msg_room_time", "classroom_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    classroom_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False
    )
    channel_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("channels.id", ondelete="CASCADE"), nullable=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="text")
    content: Mapped[str] = mapped_column(String(1000), nullable=False)
    meta: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    user: Mapped["User"] = relationship("User")  # type: ignore[name-defined]  # noqa: F821


class WhiteboardStroke(Base):
    """白板笔画：payload 为 JSON（tool / color / width / points 归一化坐标）。"""

    __tablename__ = "whiteboard_strokes"
    __table_args__ = (Index("ix_stroke_channel", "channel_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    channel_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    user: Mapped["User"] = relationship("User")  # type: ignore[name-defined]  # noqa: F821
