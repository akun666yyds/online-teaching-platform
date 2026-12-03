"""教室实时协议：聊天、白板、频道、参会状态与 WebRTC 信令。

身份：host(房主/管理员) > cohost(教师) > participant(学生)，所有特权操作服务端二次校验。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import ACCESS, decode_token
from app.database import SessionLocal, get_db
from app.models.classroom import Channel
from app.models.user import User, UserStatus
from app.services import classroom as room_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["实时教室"])


class Peer:
    def __init__(self, websocket: WebSocket, user: User, permission: str, channel_id: int):
        self.websocket = websocket
        self.user = user
        self.permission = permission
        self.channel_id = channel_id
        self.mic = False
        self.camera = False
        self.hand = False
        self.speaking = False
        self.published_camera = False
        self.published_screen = False
        self.talk_approved = permission in ("host", "cohost")

    @property
    def published(self) -> bool:
        return self.published_camera or self.published_screen

    def summary(self) -> dict[str, Any]:
        return {
            "user_id": self.user.id,
            "uid": self.user.uid,
            "username": self.user.username,
            "avatar": self.user.avatar,
            "permission": self.permission,
            "role": self.user.role.value,
            "channel_id": self.channel_id,
            "mic": self.mic,
            "camera": self.camera,
            "hand": self.hand,
            "speaking": self.speaking,
            "published": self.published,
            "published_camera": self.published_camera,
            "published_screen": self.published_screen,
            "talk_approved": self.talk_approved,
        }


class RoomManager:
    def __init__(self) -> None:
        self.rooms: dict[int, dict[int, Peer]] = {}

    def peers(self, room_id: int) -> dict[int, Peer]:
        return self.rooms.setdefault(room_id, {})

    async def connect(self, room_id: int, peer: Peer) -> None:
        # 同账号重复连接（刷新页面 / 旧连接尚未断完）：主动关掉旧连接，
        # 避免旧 WebSocket 泄漏；旧 task 收到断开后走 disconnect 的身份校验，不会误删新状态
        old = self.peers(room_id).get(peer.user.id)
        if old is not None and old is not peer:
            try:
                await old.websocket.close(code=4409)
            except Exception:  # noqa: BLE001 - 旧连接可能已死
                pass
        self.peers(room_id)[peer.user.id] = peer

    async def disconnect(self, room_id: int, peer: Peer) -> None:
        room = self.peers(room_id)
        if room.get(peer.user.id) is not peer:
            # 该账号已由新连接接管（快速退出重进 / 刷新页面）：
            # 不能广播 peer-left，否则其他人会把与新连接建立的 WebRTC 全部拆除
            return
        room.pop(peer.user.id, None)
        await self.broadcast(room_id, {"type": "rtc.peer-left", "user_id": peer.user.id})
        await self.broadcast(room_id, {"type": "presence.roster", "peers": self.roster(room_id)})

    def roster(self, room_id: int) -> list[dict]:
        return [peer.summary() for peer in self.peers(room_id).values()]

    async def send(self, peer: Peer | None, payload: dict) -> None:
        if not peer:
            return
        try:
            # send_json 底层是 json.dumps，datetime 等类型会抛 TypeError；
            # 统一先过 jsonable_encoder（与 REST 响应一致的序列化语义）
            await peer.websocket.send_json(jsonable_encoder(payload))
        except Exception:  # noqa: BLE001 - 单个连接失败不能影响广播
            logger.warning("WebSocket 发送失败：user=%s", peer.user.id)

    async def broadcast(
        self,
        room_id: int,
        payload: dict,
        exclude_user: int | None = None,
        channel_id: int | None = None,
    ) -> None:
        targets = [
            peer
            for peer in list(self.peers(room_id).values())
            if peer.user.id != exclude_user and (channel_id is None or peer.channel_id == channel_id)
        ]
        await asyncio.gather(*(self.send(peer, payload) for peer in targets))

    async def to_user(self, room_id: int, user_id: int, payload: dict) -> None:
        await self.send(self.peers(room_id).get(user_id), payload)


manager = RoomManager()


def _require_host(peer: Peer) -> None:
    if peer.permission != "host":
        raise AppError("FORBIDDEN", "只有房主可以执行此操作", 403)


def _require_manage(peer: Peer) -> None:
    if peer.permission not in ("host", "cohost"):
        raise AppError("FORBIDDEN", "只有房主或教师可以执行此操作", 403)


def _channel_id(db: Session, room_id: int, requested: Any, peer: Peer) -> int:
    if requested is not None:
        channel = db.scalar(
            select(Channel).where(Channel.id == int(requested), Channel.classroom_id == room_id)
        )
        if not channel:
            raise AppError("NOT_FOUND", "频道不存在", 404)
        return int(requested)
    return peer.channel_id


async def _handle(peer: Peer, db: Session, room_id: int, msg: dict) -> None:
    msg_type = msg.get("type")
    data = msg.get("data") or {}

    if msg_type == "ping":
        await manager.send(peer, {"type": "pong"})

    elif msg_type == "channel.join":
        peer.channel_id = _channel_id(db, room_id, data.get("channel_id"), peer)
        await manager.send(peer, {"type": "channel.joined", "channel_id": peer.channel_id})
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "channel.create":
        _require_manage(peer)
        name = str(data.get("name", "")).strip()
        if not name:
            raise AppError("BAD_REQUEST", "频道名称不能为空", 400)
        channel = room_service.create_channel(
            db, peer.user, room_id,
            type("Payload", (), {"name": name, "kind": data.get("kind", "text")})(),
        )
        await manager.broadcast(room_id, {"type": "channel.created", "channel": channel})

    elif msg_type == "channel.delete":
        _require_host(peer)
        result = room_service.delete_channel(db, peer.user, int(data["channel_id"]))
        for peers in manager.peers(room_id).values():
            if peers.channel_id == result["id"]:
                peers.channel_id = 1
        await manager.broadcast(room_id, {"type": "channel.deleted", "channel_id": result["id"]})
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "chat.send":
        channel_id = _channel_id(db, room_id, data.get("channel_id"), peer)
        kind = data.get("kind", "text")
        if kind not in ("text", "emoji", "image", "voice"):
            raise AppError("BAD_REQUEST", "消息类型不支持", 400)
        payload = type(
            "Payload",
            (),
            {
                "content": str(data.get("content", ""))[:1000],
                "channel_id": channel_id,
                "kind": kind,
                "meta": data.get("meta"),
            },
        )()
        message = room_service.post_message(db, peer.user, room_id, payload)
        await manager.broadcast(room_id, {"type": "chat.message", "message": message})

    elif msg_type == "whiteboard.stroke":
        channel_id = _channel_id(db, room_id, data.get("channel_id"), peer)
        stroke = room_service.save_stroke(db, peer.user, room_id, channel_id, data.get("payload") or {})
        await manager.broadcast(room_id, {"type": "whiteboard.stroke", "stroke": stroke})

    elif msg_type == "whiteboard.undo":
        stroke_id = room_service.remove_stroke(db, peer.user, room_id, int(data["stroke_id"]))
        if stroke_id is not None:
            await manager.broadcast(room_id, {"type": "whiteboard.removed", "stroke_id": stroke_id})

    elif msg_type == "whiteboard.clear":
        _require_manage(peer)
        channel_id = _channel_id(db, room_id, data.get("channel_id"), peer)
        room_service.clear_strokes(db, peer.user, room_id, channel_id)
        await manager.broadcast(room_id, {"type": "whiteboard.cleared", "channel_id": channel_id})

    elif msg_type == "presence.hand":
        peer.hand = bool(data.get("raised"))
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "presence.media":
        if "mic" in data:
            peer.mic = bool(data["mic"])
        if "camera" in data:
            peer.camera = bool(data["camera"])
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "presence.speaking":
        peer.speaking = bool(data.get("speaking"))
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    # ---------- WebRTC 信令（kind = camera | screen，双路共存） ----------
    elif msg_type in ("rtc.offer", "rtc.answer"):
        target_id = int(data["to"])
        await manager.to_user(
            room_id,
            target_id,
            {
                "type": msg_type,
                "from": peer.user.id,
                "from_uid": peer.user.uid,
                "sdp": data.get("sdp"),
                "kind": data.get("kind", "camera"),
            },
        )

    elif msg_type == "rtc.ice":
        target_id = int(data["to"])
        await manager.to_user(
            room_id,
            target_id,
            {
                "type": "rtc.ice",
                "from": peer.user.id,
                "candidate": data.get("candidate"),
                "kind": data.get("kind", "camera"),
            },
        )

    elif msg_type == "rtc.publish":
        kind = data.get("kind", "camera")
        if kind == "screen":
            # 屏幕共享复用连麦授权状态
            if not peer.talk_approved:
                raise AppError("FORBIDDEN", "连麦需要主持人批准", 403)
            peer.published_screen = True
        else:
            if not peer.talk_approved:
                raise AppError("FORBIDDEN", "连麦需要主持人批准", 403)
            peer.published_camera = True
            peer.camera = bool(data.get("camera", True))
            peer.mic = bool(data.get("mic", True))
        await manager.broadcast(
            room_id,
            {
                "type": "rtc.peer-published",
                "user_id": peer.user.id,
                "uid": peer.user.uid,
                "username": peer.user.username,
                "kind": kind,
                "camera": peer.camera,
                "mic": peer.mic,
            },
            exclude_user=peer.user.id,
        )
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "rtc.unpublish":
        kind = data.get("kind", "camera")
        if kind == "screen":
            peer.published_screen = False
        else:
            peer.published_camera = False
            peer.camera = False
        await manager.broadcast(
            room_id,
            {"type": "rtc.peer-left", "user_id": peer.user.id, "kind": kind},
            exclude_user=peer.user.id,
        )
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "host.mute-all":
        _require_manage(peer)
        for other in manager.peers(room_id).values():
            if other.user.id != peer.user.id:
                other.mic = False
        await manager.broadcast(room_id, {"type": "host.mute-all"}, exclude_user=peer.user.id)
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "host.talk":
        _require_host(peer)
        target_id = int(data["user_id"])
        target = manager.peers(room_id).get(target_id)
        if not target:
            raise AppError("NOT_FOUND", "该成员不在教室中", 404)
        target.talk_approved = bool(data.get("approved", True))
        await manager.send(target, {"type": "host.talk", "approved": target.talk_approved})
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    elif msg_type == "host.kick":
        _require_host(peer)
        target_id = int(data["user_id"])
        target = manager.peers(room_id).get(target_id)
        if not target:
            raise AppError("NOT_FOUND", "该成员不在教室中", 404)
        await manager.send(target, {"type": "host.kicked", "message": "你已被主持人移出教室"})
        await target.websocket.close(code=4403)
        await manager.broadcast(room_id, {"type": "presence.roster", "peers": manager.roster(room_id)})

    else:
        raise AppError("BAD_REQUEST", f"未知消息类型：{msg_type}", 400)


@router.websocket("/ws/classrooms/{classroom_id}")
async def classroom_socket(
    websocket: WebSocket,
    classroom_id: int,
    token: str = Query(..., description="access_token"),
) -> None:
    db: Session = SessionLocal()
    peer: Peer | None = None
    try:
        try:
            payload = decode_token(token, ACCESS)
        except ValueError:
            await websocket.close(code=4401)
            return

        user = db.get(User, int(payload["sub"]))
        if not user or user.status != UserStatus.ACTIVE or user.token_version != payload["ver"]:
            await websocket.close(code=4401)
            return

        try:
            room = room_service.ensure_member(db, classroom_id, user)
        except AppError:
            await websocket.close(code=4403)
            return

        default_channel = db.scalar(
            select(Channel).where(Channel.classroom_id == classroom_id).order_by(Channel.id)
        )
        await websocket.accept()
        peer = Peer(websocket, user, room_service.permission_of(room, user), default_channel.id if default_channel else 0)
        await manager.connect(classroom_id, peer)
        await manager.send(peer, {"type": "snapshot", "data": room_service.meeting_snapshot(db, user, classroom_id)})
        await manager.broadcast(classroom_id, {"type": "presence.roster", "peers": manager.roster(classroom_id)})

        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
                if not isinstance(msg, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                await manager.send(peer, {"type": "error", "message": "消息格式错误"})
                continue
            try:
                await _handle(peer, db, classroom_id, msg)
            except AppError as exc:
                await manager.send(peer, {"type": "error", "code": exc.code, "message": exc.message})
            except Exception as exc:  # noqa: BLE001
                logger.exception("WebSocket 消息处理失败：%s", msg.get("type"))
                await manager.send(peer, {"type": "error", "message": "服务器处理失败"})
    except WebSocketDisconnect:
        pass
    finally:
        if peer:
            await manager.disconnect(classroom_id, peer)
        db.close()
