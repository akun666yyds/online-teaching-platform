"""教室接口：教师管理、加入退出、多频道、聊天与白板。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.response import ok
from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.classroom import (
    ChannelCreate,
    ChannelOut,
    ClassroomCreate,
    ClassroomOut,
    ClassroomUpdate,
    JoinRequest,
    MemberOut,
    MessageCreate,
    MessageOut,
    StrokeOut,
)
from app.schemas.user import ApiResponse
from app.services import classroom as classroom_service
from app.services import upload as upload_service

router = APIRouter(prefix="/classrooms", tags=["教室"])


@router.post("", response_model=ApiResponse[ClassroomOut], summary="创建教室（仅教师）")
def create(
    payload: ClassroomCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    room = classroom_service.create_classroom(db, user, payload)
    return ok(classroom_service.describe(db, room, user), "教室已创建")


@router.get("/owned", response_model=ApiResponse[list[ClassroomOut]], summary="我创建的教室")
def owned(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return ok(classroom_service.list_owned(db, user))


@router.get("/joined", response_model=ApiResponse[list[ClassroomOut]], summary="已加入的其他老师教室")
def joined(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return ok(classroom_service.list_joined(db, user))


@router.get("/{classroom_id}", response_model=ApiResponse[ClassroomOut], summary="教室详情")
def detail(
    classroom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.get_classroom_detail(db, user, classroom_id))


@router.patch("/{classroom_id}", response_model=ApiResponse[ClassroomOut], summary="重命名 / 改口令（房主）")
def update(
    classroom_id: int,
    payload: ClassroomUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    room = classroom_service.update_classroom(db, user, classroom_id, payload)
    return ok(classroom_service.describe(db, room, user), "教室已更新")


@router.delete("/{classroom_id}", response_model=ApiResponse[dict], summary="删除教室（房主）")
def delete(
    classroom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    classroom_service.delete_classroom(db, user, classroom_id)
    return ok({}, "教室已删除")


@router.post("/{classroom_id}/join", response_model=ApiResponse[ClassroomOut], summary="加入教室")
def join(
    classroom_id: int,
    payload: JoinRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    code = payload.code if payload else None
    room = classroom_service.join_classroom(db, user, classroom_id, code)
    return ok(classroom_service.describe(db, room, user), "已进入教室")


@router.post("/{classroom_id}/leave", response_model=ApiResponse[dict], summary="退出教室并清空缓存")
def leave(
    classroom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    classroom_service.leave_classroom(db, user, classroom_id)
    return ok({}, "已退出教室")


@router.get("/{classroom_id}/members", response_model=ApiResponse[list[MemberOut]], summary="教室成员")
def members(
    classroom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.list_members(db, user, classroom_id))


@router.get("/{classroom_id}/messages", response_model=ApiResponse[list[MessageOut]], summary="聊天记录")
def messages(
    classroom_id: int,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.list_messages(db, user, classroom_id, limit))


@router.post("/{classroom_id}/messages", response_model=ApiResponse[MessageOut], summary="发送消息")
def send_message(
    classroom_id: int,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.post_message(db, user, classroom_id, payload), "发送成功")


@router.get("/{classroom_id}/snapshot", response_model=ApiResponse[dict], summary="会议快照")
def snapshot(
    classroom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.meeting_snapshot(db, user, classroom_id))


@router.get("/{classroom_id}/channels", response_model=ApiResponse[list[ChannelOut]], summary="频道列表")
def channels(
    classroom_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.list_channels(db, user, classroom_id))


@router.post("/{classroom_id}/channels", response_model=ApiResponse[ChannelOut], summary="创建频道")
def create_channel(
    classroom_id: int,
    payload: ChannelCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.create_channel(db, user, classroom_id, payload), "频道已创建")


@router.delete("/channels/{channel_id}", response_model=ApiResponse[dict], summary="删除频道（房主）")
def delete_channel(
    channel_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.delete_channel(db, user, channel_id), "频道已删除")


@router.get("/{classroom_id}/channels/{channel_id}/strokes", response_model=ApiResponse[list[StrokeOut]], summary="白板笔画")
def strokes(
    classroom_id: int,
    channel_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return ok(classroom_service.list_strokes(db, user, classroom_id, channel_id))


@router.get("/{classroom_id}/channels/{channel_id}/messages", response_model=ApiResponse[list[MessageOut]], summary="频道聊天记录")
def channel_messages(
    classroom_id: int,
    channel_id: int,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    messages = [m for m in classroom_service.list_messages(db, user, classroom_id, limit) if m["channel_id"] == channel_id]
    return ok(messages)


@router.post("/{classroom_id}/upload", response_model=ApiResponse[dict], summary="上传聊天图片或语音")
async def upload_file(
    classroom_id: int,
    file: UploadFile = File(...),
    category: str = Query(default="image", pattern="^(image|voice)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    classroom_service.ensure_member(db, classroom_id, user)
    url = await upload_service.save_classroom_file(classroom_id, file, category)
    return ok({"url": url, "category": category}, "上传成功")
