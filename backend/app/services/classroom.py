"""教室管理、多频道、消息、白板与权限判定。"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, bad_request, conflict, forbidden, not_found
from app.models.classroom import (
    Channel,
    Classroom,
    ClassroomMember,
    ClassroomMessage,
    WhiteboardStroke,
)
from app.models.user import User, UserRole
from app.schemas.classroom import (
    ChannelCreate,
    ClassroomCreate,
    ClassroomOut,
    ClassroomUpdate,
    MessageCreate,
)

DEFAULT_CHANNELS = ("主频道", "讨论一组", "讨论二组")


def ensure_member(db: Session, classroom_id: int, user: User) -> Classroom:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    return room


def permission_of(room: Classroom, user: User) -> str:
    """房主 > 教师联席主持 > 学生参与者。"""
    if room.owner_id == user.id or user.role == UserRole.ADMIN:
        return "host"
    if user.role == UserRole.TEACHER:
        return "cohost"
    return "participant"


def can_manage(room: Classroom, user: User) -> bool:
    return permission_of(room, user) in ("host", "cohost")


def _get_room(db: Session, classroom_id: int) -> Classroom:
    room = db.get(Classroom, classroom_id)
    if not room:
        raise not_found("教室不存在")
    return room


def _membership(db: Session, room_id: int, user_id: int) -> ClassroomMember | None:
    return db.scalar(
        select(ClassroomMember).where(
            ClassroomMember.classroom_id == room_id, ClassroomMember.user_id == user_id
        )
    )


def _require_member(db: Session, room: Classroom, user: User) -> None:
    if room.owner_id != user.id and _membership(db, room.id, user.id) is None:
        raise forbidden("你还没有加入这间教室")


def _require_owner(room: Classroom, user: User) -> None:
    if room.owner_id != user.id:
        raise forbidden("只有房主可以管理这间教室")


def _to_out(db: Session, room: Classroom, user: User) -> ClassroomOut:
    owner = db.get(User, room.owner_id)
    count = db.scalar(
        select(func.count()).select_from(ClassroomMember).where(ClassroomMember.classroom_id == room.id)
    )
    is_owner = room.owner_id == user.id
    return ClassroomOut(
        id=room.id,
        name=room.name,
        has_code=bool(room.code),
        code=room.code if is_owner else None,
        owner_id=room.owner_id,
        owner_uid=owner.uid if owner else "",
        owner_name=owner.username if owner else "",
        member_count=int(count or 0),
        is_owner=is_owner,
        created_at=room.created_at,
    )


def describe(db: Session, room: Classroom, user: User) -> ClassroomOut:
    return _to_out(db, room, user)


def get_classroom_detail(db: Session, user: User, classroom_id: int) -> ClassroomOut:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    return _to_out(db, room, user)


def create_classroom(db: Session, user: User, payload: ClassroomCreate) -> Classroom:
    if user.role not in (UserRole.TEACHER, UserRole.ADMIN):
        raise forbidden("只有教师可以创建教室")
    name = payload.name.strip()
    if not name:
        raise bad_request("教室名称不能为空")

    room = Classroom(name=name, code=payload.code or None, owner_id=user.id)
    db.add(room)
    db.flush()  # 取得自增 id
    db.add(ClassroomMember(classroom_id=room.id, user_id=user.id, role_in_room="owner"))
    for index, channel_name in enumerate(DEFAULT_CHANNELS):
        db.add(
            Channel(
                classroom_id=room.id,
                name=channel_name,
                kind="main" if index == 0 else "text",
                created_by=user.id,
            )
        )
    db.commit()
    db.refresh(room)
    return room


def list_owned(db: Session, user: User) -> list[ClassroomOut]:
    rooms = db.scalars(
        select(Classroom).where(Classroom.owner_id == user.id).order_by(Classroom.created_at.desc())
    ).all()
    return [_to_out(db, room, user) for room in rooms]


def list_joined(db: Session, user: User) -> list[ClassroomOut]:
    """其他老师的教室，按加入时间倒序——即本地缓存的教室列表。"""
    rooms = db.scalars(
        select(Classroom)
        .join(ClassroomMember, ClassroomMember.classroom_id == Classroom.id)
        .where(ClassroomMember.user_id == user.id, Classroom.owner_id != user.id)
        .order_by(ClassroomMember.joined_at.desc())
    ).all()
    return [_to_out(db, room, user) for room in rooms]


def update_classroom(db: Session, user: User, classroom_id: int, payload: ClassroomUpdate) -> Classroom:
    room = _get_room(db, classroom_id)
    _require_owner(room, user)

    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            raise bad_request("教室名称不能为空")
        room.name = name
    if "code" in data:
        room.code = data["code"] or None  # 空字符串 -> 取消口令

    db.add(room)
    db.commit()
    db.refresh(room)
    return room


def delete_classroom(db: Session, user: User, classroom_id: int) -> None:
    room = _get_room(db, classroom_id)
    _require_owner(room, user)

    # 显式清理子表，兼容未开启外键级联的 SQLite
    channel_ids = list(db.scalars(select(Channel.id).where(Channel.classroom_id == room.id)).all())
    if channel_ids:
        db.execute(delete(WhiteboardStroke).where(WhiteboardStroke.channel_id.in_(channel_ids)))
        db.execute(delete(ClassroomMessage).where(ClassroomMessage.channel_id.in_(channel_ids)))
        db.execute(delete(Channel).where(Channel.id.in_(channel_ids)))
    db.execute(delete(ClassroomMessage).where(ClassroomMessage.classroom_id == room.id))
    db.execute(delete(ClassroomMember).where(ClassroomMember.classroom_id == room.id))
    db.delete(room)
    db.commit()


def join_classroom(db: Session, user: User, classroom_id: int, code: str | None) -> Classroom:
    room = _get_room(db, classroom_id)
    if room.owner_id == user.id:
        return room
    if room.code and (not code or code != room.code):
        raise AppError("CLASSROOM_CODE_WRONG", "教室口令错误", 403)
    if _membership(db, room.id, user.id) is None:
        db.add(ClassroomMember(classroom_id=room.id, user_id=user.id, role_in_room="member"))
        db.commit()
    return room


def leave_classroom(db: Session, user: User, classroom_id: int) -> None:
    room = _get_room(db, classroom_id)
    if room.owner_id == user.id:
        raise forbidden("房主不能退出自己创建的教室，请删除教室")

    member = _membership(db, room.id, user.id)
    if member:
        db.delete(member)
    # 清空该教室中本人的聊天缓存
    db.execute(
        delete(ClassroomMessage).where(
            ClassroomMessage.classroom_id == room.id, ClassroomMessage.user_id == user.id
        )
    )
    db.commit()


def list_members(db: Session, user: User, classroom_id: int) -> list[dict]:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    rows = db.execute(
        select(ClassroomMember, User)
        .join(User, User.id == ClassroomMember.user_id)
        .where(ClassroomMember.classroom_id == room.id)
        .order_by(ClassroomMember.joined_at)
    ).all()
    return [
        {
            "user_id": user_row.id,
            "uid": user_row.uid,
            "username": user_row.username,
            "avatar": user_row.avatar,
            "role_in_room": membership.role_in_room,
            "permission": permission_of(room, user_row),
            "role": user_row.role.value,
        }
        for membership, user_row in rows
    ]


def list_messages(db: Session, user: User, classroom_id: int, limit: int = 100) -> list[dict]:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    rows = db.execute(
        select(ClassroomMessage, User)
        .join(User, User.id == ClassroomMessage.user_id)
        .where(ClassroomMessage.classroom_id == room.id)
        .order_by(ClassroomMessage.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": message.id,
            "user_id": user_row.id,
            "uid": user_row.uid,
            "username": user_row.username,
            "avatar": user_row.avatar,
            "channel_id": message.channel_id,
            "kind": message.kind,
            "meta": json.loads(message.meta) if message.meta else None,
            "content": message.content,
            "created_at": message.created_at,
        }
        for message, user_row in reversed(rows)
    ]


def post_message(db: Session, user: User, classroom_id: int, payload: MessageCreate) -> dict:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    content = payload.content.strip()
    if not content:
        raise bad_request("消息内容不能为空")
    channel_id = payload.channel_id
    if channel_id is None:
        first = db.scalar(select(Channel).where(Channel.classroom_id == room.id).order_by(Channel.id))
        channel_id = first.id if first else None
    elif not db.scalar(select(Channel).where(Channel.id == channel_id, Channel.classroom_id == room.id)):
        raise not_found("频道不存在")

    message = ClassroomMessage(
        classroom_id=room.id,
        channel_id=channel_id,
        user_id=user.id,
        kind=payload.kind,
        content=content,
        meta=json.dumps(payload.meta, ensure_ascii=False) if payload.meta else None,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return {
        "id": message.id,
        "channel_id": message.channel_id,
        "user_id": user.id,
        "uid": user.uid,
        "username": user.username,
        "avatar": user.avatar,
        "kind": message.kind,
        "meta": payload.meta,
        "content": message.content,
        "created_at": message.created_at,
    }


# ---------- 多频道 ----------
def list_channels(db: Session, user: User, classroom_id: int) -> list[dict]:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    rows = db.scalars(select(Channel).where(Channel.classroom_id == room.id).order_by(Channel.id)).all()
    return [
        {"id": row.id, "classroom_id": row.classroom_id, "name": row.name, "kind": row.kind, "created_at": row.created_at}
        for row in rows
    ]


def create_channel(db: Session, user: User, classroom_id: int, payload: ChannelCreate) -> dict:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    if not can_manage(room, user):
        raise forbidden("只有房主或教师可以创建频道")
    exists = db.scalar(select(Channel).where(Channel.classroom_id == room.id, Channel.name == payload.name))
    if exists:
        raise conflict("该频道已存在", "CHANNEL_EXISTS")
    channel = Channel(
        classroom_id=room.id, name=payload.name, kind=payload.kind, created_by=user.id
    )
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return {"id": channel.id, "classroom_id": channel.classroom_id, "name": channel.name, "kind": channel.kind, "created_at": channel.created_at}


def delete_channel(db: Session, user: User, channel_id: int) -> dict:
    channel = db.get(Channel, channel_id)
    if not channel:
        raise not_found("频道不存在")
    room = _get_room(db, channel.classroom_id)
    if room.owner_id != user.id:
        raise forbidden("只有房主可以删除频道")
    db.execute(delete(WhiteboardStroke).where(WhiteboardStroke.channel_id == channel.id))
    db.execute(delete(ClassroomMessage).where(ClassroomMessage.channel_id == channel.id))
    db.delete(channel)
    db.commit()
    return {"id": channel_id}


def get_channel(db: Session, classroom_id: int, channel_id: int) -> Channel:
    channel = db.get(Channel, channel_id)
    if not channel or channel.classroom_id != classroom_id:
        raise not_found("频道不存在")
    return channel


# ---------- 白板 ----------
def list_strokes(db: Session, user: User, classroom_id: int, channel_id: int) -> list[dict]:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    get_channel(db, classroom_id, channel_id)
    rows = db.execute(
        select(WhiteboardStroke, User)
        .join(User, User.id == WhiteboardStroke.user_id)
        .where(WhiteboardStroke.channel_id == channel_id)
        .order_by(WhiteboardStroke.created_at)
    ).all()
    return [
        {
            "id": stroke.id,
            "channel_id": stroke.channel_id,
            "user_id": stroke.user_id,
            "uid": user_row.uid,
            "username": user_row.username,
            "payload": json.loads(stroke.payload),
            "created_at": stroke.created_at,
        }
        for stroke, user_row in rows
    ]


def save_stroke(db: Session, user: User, classroom_id: int, channel_id: int, payload: dict) -> dict:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    get_channel(db, classroom_id, channel_id)
    stroke = WhiteboardStroke(
        channel_id=channel_id, user_id=user.id, payload=json.dumps(payload, ensure_ascii=False)
    )
    db.add(stroke)
    db.commit()
    db.refresh(stroke)
    return {
        "id": stroke.id,
        "channel_id": stroke.channel_id,
        "user_id": user.id,
        "uid": user.uid,
        "username": user.username,
        "payload": payload,
        "created_at": stroke.created_at,
    }


def remove_stroke(db: Session, user: User, classroom_id: int, stroke_id: int) -> int | None:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    stroke = db.get(WhiteboardStroke, stroke_id)
    if not stroke:
        return None
    channel = db.get(Channel, stroke.channel_id)
    if not channel or channel.classroom_id != classroom_id:
        return None
    if stroke.user_id != user.id and not can_manage(room, user):
        raise forbidden("只能撤销自己的笔画，房主 / 教师可撤销任意笔画")
    db.delete(stroke)
    db.commit()
    return stroke_id


def clear_strokes(db: Session, user: User, classroom_id: int, channel_id: int) -> int:
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    if not can_manage(room, user):
        raise forbidden("只有房主或教师可以清空白板")
    get_channel(db, classroom_id, channel_id)
    result = db.execute(delete(WhiteboardStroke).where(WhiteboardStroke.channel_id == channel_id))
    db.commit()
    return result.rowcount or 0


def meeting_snapshot(db: Session, user: User, classroom_id: int) -> dict:
    """一次性拉取频道、消息、白板与成员，WebSocket 连接后前端再收增量。"""
    room = _get_room(db, classroom_id)
    _require_member(db, room, user)
    return {
        "room": {
            "id": room.id,
            "name": room.name,
            "owner_id": room.owner_id,
            "my_permission": permission_of(room, user),
        },
        "channels": list_channels(db, user, classroom_id),
        "messages": list_messages(db, user, classroom_id, limit=200),
        "strokes": {
            str(channel["id"]): list_strokes(db, user, classroom_id, channel["id"])
            for channel in list_channels(db, user, classroom_id)
        },
        "members": list_members(db, user, classroom_id),
    }
