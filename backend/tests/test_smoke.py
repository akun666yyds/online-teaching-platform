"""后端冒烟测试：SQLite 替身验证账号 + 资料 + 教室 + 多频道 + 白板 + 实时权限全流程。

运行：cd backend && python tests/test_smoke.py
SQLite 下 BIGINT 主键不自增，测试里把主键临时降级成 INTEGER；生产仍为 MySQL。
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ["DATABASE_URL"] = f"sqlite:///{ROOT / 'tests' / 'smoke.db'}".replace("\\", "/")
os.environ["RETENTION_ENABLED"] = "false"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["JWT_SECRET"] = "smoke-test-secret-which-is-long-enough-2026"
os.environ["ACCOUNT_IDLE_DAYS"] = "90"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Integer, select  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.classroom import (  # noqa: E402
    Channel,
    Classroom,
    ClassroomMember,
    ClassroomMessage,
    WhiteboardStroke,
)
from app.models.user import User, UserRole  # noqa: E402
from app.schemas.user import RegisterRequest  # noqa: E402
from app.services.auth import register  # noqa: E402
from app.ws.classroom import Peer, _handle  # noqa: E402

# SQLite 下所有 BIGINT 主键都不自增，统一降级
for model in (
    User,
    Classroom,
    ClassroomMember,
    ClassroomMessage,
    Channel,
    WhiteboardStroke,
):
    model.__table__.columns["id"].type = Integer()
# smoke.db 可能是上一次运行遗留的旧结构（BIGINT 主键），先删表按新类型重建
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)
client = TestClient(app)


def check(label: str, condition: bool, extra: str = "") -> None:
    print(f"[{'PASS' if condition else 'FAIL'}] {label} {extra}")
    if not condition:
        raise AssertionError(label)


class FakeWebSocket:
    """轻量 WS mock：只记录 send_json / close，供 _handle 单元级验证权限。"""

    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.closed: bool = False

    async def send_json(self, payload: dict) -> None:
        self.sent.append(payload)

    async def close(self, code: int = 1000) -> None:
        self.closed = True

    def types(self) -> list[str]:
        return [m.get("type") for m in self.sent]


def has(ws: FakeWebSocket, msg_type: str) -> bool:
    return msg_type in ws.types()


# 先清子表再清父表，兼容未开启外键级联的 SQLite
with SessionLocal() as db:
    db.query(WhiteboardStroke).delete()
    db.query(ClassroomMessage).delete()
    db.query(Channel).delete()
    db.query(ClassroomMember).delete()
    db.query(Classroom).delete()
    db.query(User).delete()
    db.commit()

# ---------- 注册：UID / 展示用户名 / 角色 / job ----------
student = {
    "uid": "smoke_student",
    "username": "小明同学",
    "password": "Smoke@2026",
    "email": "student@smoke.test",
    "job": "前端工程师",
    "role": "student",
}
teacher = {
    "uid": "smoke_teacher",
    "username": "李老师",
    "password": "Smoke@2026",
    "job": "高中数学教师",
    "role": "teacher",
}
for payload in (student, teacher):
    response = client.post("/api/v1/auth/register", json=payload)
    check(f"注册 {payload['uid']}", response.status_code == 200, response.text[:180])
    data = response.json()["data"]
    check(
        "  uid / 展示名 / role / job",
        data["uid"] == payload["uid"]
        and data["username"] == payload["username"]
        and data["role"] == payload["role"]
        and data["job"] == payload["job"],
    )

response = client.post("/api/v1/auth/register", json=student)
check("重复 UID 被拒绝", response.status_code == 409, response.json().get("code", ""))

response = client.post(
    "/api/v1/auth/register", json={**student, "uid": "smoke_admin_user", "role": "admin"}
)
check("公开注册不能选管理员", response.status_code == 422)

# ---------- 登录 / 令牌 / 资料 ----------
response = client.post(
    "/api/v1/auth/login", json={"uid": student["uid"], "password": "wrong-password"}
)
check("错误密码被拒绝", response.status_code == 401, response.json().get("code", ""))

response = client.post(
    "/api/v1/auth/login", json={"uid": student["uid"], "password": student["password"]}
)
check("登录成功", response.status_code == 200, response.text[:150])
tokens = response.json()["data"]
headers = {"Authorization": f"Bearer {tokens['access_token']}"}

response = client.get("/api/v1/auth/me", headers=headers)
check("获取当前用户", response.status_code == 200, response.text[:150])
check(
    "  返回 uid / job / 回收倒计时",
    response.json()["data"]["uid"] == student["uid"]
    and response.json()["data"]["job"] == "前端工程师"
    and response.json()["data"]["days_until_reclaim"] == 90,
)

# ---------- 个人资料：可改展示名，不可改 UID ----------
response = client.patch(
    "/api/v1/users/me",
    json={
        "username": "小明爱数学",
        "motto": "每天进步一点点",
        "gender": "male",
        "birthday": "2005-06-15",
    },
    headers=headers,
)
check("编辑个人资料", response.status_code == 200, response.text[:180])
profile = response.json()["data"]
check(
    "  展示名已更新 / UID 不可变",
    profile["username"] == "小明爱数学" and profile["uid"] == student["uid"],
)

# ---------- 改密：旧 token 立即失效 ----------
response = client.post(
    "/api/v1/auth/change-password",
    json={
        "uid": student["uid"],
        "old_password": student["password"],
        "new_password": "Smoke@2027",
    },
    headers=headers,
)
check("Bearer 改密成功", response.status_code == 200, response.text[:150])
check("改密后旧 token 失效", client.get("/api/v1/auth/me", headers=headers).status_code == 401)

response = client.post(
    "/api/v1/auth/login", json={"uid": student["uid"], "password": "Smoke@2027"}
)
check("新密码可登录", response.status_code == 200, response.text[:150])
new_headers = {"Authorization": f"Bearer {response.json()['data']['access_token']}"}

# ---------- 90 天回收 ----------
with SessionLocal() as db:
    admin = register(
        db,
        RegisterRequest(uid="smoke_admin", username="管理员", password="Admin@123456"),
        role=UserRole.ADMIN,
    )
    admin_id = admin.id

response = client.post(
    "/api/v1/auth/login", json={"uid": "smoke_admin", "password": "Admin@123456"}
)
check("管理员登录", response.status_code == 200, response.text[:150])
admin_headers = {"Authorization": f"Bearer {response.json()['data']['access_token']}"}

with SessionLocal() as db:
    target = db.scalar(select(User).where(User.uid == student["uid"]))
    student_id = target.id
    target.last_active_at = datetime.now() - timedelta(days=91)
    db.add(target)
    db.commit()

response = client.post("/api/v1/admin/accounts/reclaim", headers=admin_headers)
check("手动触发回收", response.status_code == 200, response.text[:150])
check("  至少回收 1 个账号", response.json()["data"]["reclaimed"] >= 1)

response = client.post(
    "/api/v1/auth/login", json={"uid": student["uid"], "password": "Smoke@2027"}
)
check("被回收账号禁止登录", response.status_code == 410, response.json().get("code", ""))

response = client.post(f"/api/v1/admin/accounts/{student_id}/restore", headers=admin_headers)
check("管理员恢复账号", response.status_code == 200, response.text[:150])

response = client.post(
    "/api/v1/auth/login", json={"uid": student["uid"], "password": "Smoke@2027"}
)
check("恢复后可登录", response.status_code == 200, response.text[:150])
student_token = response.json()["data"]["access_token"]
new_headers = {"Authorization": f"Bearer {student_token}"}

check("未登录访问管理接口被拒绝", client.get("/api/v1/admin/accounts").status_code == 401)
check(
    "学生访问管理接口被拒绝",
    client.get("/api/v1/admin/accounts", headers=new_headers).status_code == 403,
)

# ---------- 教室 ----------
teacher_login = client.post(
    "/api/v1/auth/login", json={"uid": teacher["uid"], "password": teacher["password"]}
)
teacher_token = teacher_login.json()["data"]["access_token"]
teacher_headers = {"Authorization": f"Bearer {teacher_token}"}

response = client.post(
    "/api/v1/classrooms",
    json={"name": "高一数学同步课堂", "code": "123456"},
    headers=teacher_headers,
)
check("教师创建带口令教室", response.status_code == 200, response.text[:180])
room = response.json()["data"]
room_id = room["id"]
check(
    "  房主绑定 / 口令仅房主可见",
    room["is_owner"] and room["code"] == "123456" and room["has_code"],
)

response = client.post("/api/v1/classrooms", json={"name": "学生不能建"}, headers=new_headers)
check("学生创建教室被拒绝", response.status_code == 403)

owned = client.get("/api/v1/classrooms/owned", headers=teacher_headers).json()["data"]
check("我的教室列表包含新教室", any(r["id"] == room_id for r in owned))

response = client.post(
    f"/api/v1/classrooms/{room_id}/join", json={"code": "000000"}, headers=new_headers
)
check("错误口令被拒绝", response.status_code == 403, response.json().get("code", ""))

response = client.post(
    f"/api/v1/classrooms/{room_id}/join", json={"code": "123456"}, headers=new_headers
)
check("正确口令加入教室", response.status_code == 200, response.text[:150])
check("  口令对学生不可见", response.json()["data"]["code"] is None)

joined = client.get("/api/v1/classrooms/joined", headers=new_headers).json()["data"]
check("已加入列表包含教师教室", any(r["id"] == room_id for r in joined))

# ---------- 多频道 ----------
channels = client.get(f"/api/v1/classrooms/{room_id}/channels", headers=teacher_headers).json()["data"]
check(
    "  创建教室自动生成默认频道",
    len(channels) == 3 and channels[0]["name"] == "主频道" and channels[0]["kind"] == "main",
    str([c["name"] for c in channels]),
)
main_channel_id = channels[0]["id"]
discuss_channel_id = channels[1]["id"]

response = client.post(
    f"/api/v1/classrooms/{room_id}/messages",
    json={"content": "主频道消息", "channel_id": main_channel_id},
    headers=new_headers,
)
check("学生向主频道发消息", response.status_code == 200, response.text[:150])
check("  消息带 channel_id", response.json()["data"]["channel_id"] == main_channel_id)

response = client.post(
    f"/api/v1/classrooms/{room_id}/messages",
    json={"content": "讨论组消息", "channel_id": discuss_channel_id, "kind": "emoji", "meta": {"emoji": "👍"}},
    headers=new_headers,
)
check("学生向讨论频道发 emoji", response.status_code == 200, response.text[:150])

main_msgs = client.get(
    f"/api/v1/classrooms/{room_id}/channels/{main_channel_id}/messages", headers=teacher_headers
).json()["data"]
discuss_msgs = client.get(
    f"/api/v1/classrooms/{room_id}/channels/{discuss_channel_id}/messages", headers=teacher_headers
).json()["data"]
check(
    "  频道聊天隔离",
    len(main_msgs) == 1
    and main_msgs[0]["content"] == "主频道消息"
    and len(discuss_msgs) == 1
    and discuss_msgs[0]["kind"] == "emoji"
    and discuss_msgs[0]["meta"]["emoji"] == "👍",
)

response = client.post(
    f"/api/v1/classrooms/{room_id}/channels",
    json={"name": "实验频道"},
    headers=teacher_headers,
)
check("房主创建频道", response.status_code == 200, response.text[:150])
new_channel_id = response.json()["data"]["id"]
check(
    "学生创建频道被拒",
    client.post(
        f"/api/v1/classrooms/{room_id}/channels",
        json={"name": "学生频道"},
        headers=new_headers,
    ).status_code
    == 403,
)

# ---------- 白板 ----------
stroke_payload = {"tool": "pen", "color": "#FE2C55", "width": 4, "points": [[0.1, 0.2], [0.3, 0.4]]}
from app.database import SessionLocal as _SL  # noqa: E402
from app.models.user import User as _User  # noqa: E402
from app.services.classroom import save_stroke  # noqa: E402

with _SL() as db:
    stu = db.scalar(select(_User).where(_User.uid == student["uid"]))
    stroke = save_stroke(db, stu, room_id, main_channel_id, stroke_payload)

check("保存白板笔画", stroke["id"] is not None and stroke["payload"] == stroke_payload)
strokes = client.get(
    f"/api/v1/classrooms/{room_id}/channels/{main_channel_id}/strokes", headers=teacher_headers
).json()["data"]
check("读取白板笔画", len(strokes) == 1 and strokes[0]["payload"]["tool"] == "pen", str(strokes[:1]))

# 清屏权限走 WebSocket 校验（见下方 WS 用例）

# ---------- WebSocket 快照 / 频道 / 权限 ----------
# ---------- 会议快照（REST） ----------
snap_resp = client.get(f"/api/v1/classrooms/{room_id}/snapshot", headers=teacher_headers)
check("会议快照接口", snap_resp.status_code == 200, snap_resp.text[:150])
snap = snap_resp.json()["data"]
check(
    "  快照含房主权限 / 4 频道 / 成员 / 白板",
    snap["room"]["my_permission"] == "host"
    and len(snap["channels"]) == 4
    and len(snap["members"]) == 2
    and str(main_channel_id) in snap["strokes"],
)

# ---------- 实时权限（直接驱动 _handle，绕开 TestClient 的 WS portal） ----------
# 说明：TestClient 的 WebSocket 上下文管理器与服务端 asyncio.gather 广播在本沙箱
# 事件循环下会互相阻塞，属于测试框架限制；这里对真实 _handle 做单元级验证。
from app.ws.classroom import manager  # noqa: E402

with SessionLocal() as db:
    teacher_user = db.scalar(select(User).where(User.uid == teacher["uid"]))
    student_user = db.scalar(select(User).where(User.uid == student["uid"]))

    t_ws, s_ws = FakeWebSocket(), FakeWebSocket()
    t_peer = Peer(t_ws, teacher_user, "host", main_channel_id)
    s_peer = Peer(s_ws, student_user, "participant", main_channel_id)
    # 直接注入房间 peers，让广播有目标（_handle 不负责 connect）
    room_peers = manager.peers(room_id)
    room_peers[teacher_user.id] = t_peer
    room_peers[student_user.id] = s_peer

    from app.core.errors import AppError  # noqa: E402

    def run_handle(peer, msg):
        """_handle 内抛出的 AppError 由 socket 循环转成 error 帧；这里直接捕获记录。"""
        try:
            asyncio.run(_handle(peer, db, room_id, msg))
        except AppError as exc:
            peer.websocket.sent.append({"type": "error", "code": exc.code, "message": exc.message})

    # 学生未批准连麦 -> rtc.publish 被拒绝（error 回给本人）
    run_handle(s_peer, {"type": "rtc.publish", "data": {"camera": True}})
    check(
        "  学生未批准推流被拒",
        any(m.get("code") == "FORBIDDEN" and m.get("type") == "error" for m in s_ws.sent),
        str(s_ws.sent),
    )

    # 房主批准连麦 -> 学生收到 host.talk，talk_approved 置真
    run_handle(t_peer, {"type": "host.talk", "data": {"user_id": student_id, "approved": True}})
    check(
        "  房主批准连麦",
        s_peer.talk_approved and any(m.get("type") == "host.talk" and m.get("approved") for m in s_ws.sent),
        str(s_ws.sent),
    )

    # 批准后再次推流 -> 广播 peer-published 给房主
    run_handle(s_peer, {"type": "rtc.publish", "data": {"camera": True}})
    check(
        "  批准后推流成功广播",
        any(m.get("type") == "rtc.peer-published" and m.get("user_id") == student_id for m in t_ws.sent),
        str(t_ws.sent),
    )

    # 学生清空白板被拒
    run_handle(s_peer, {"type": "whiteboard.clear", "data": {"channel_id": main_channel_id}})
    check(
        "  WS 学生清空白板被拒",
        any(m.get("type") == "error" and m.get("code") == "FORBIDDEN" for m in s_ws.sent),
        str(s_ws.sent),
    )

    # 房主清空白板 -> 广播 whiteboard.cleared
    run_handle(t_peer, {"type": "whiteboard.clear", "data": {"channel_id": main_channel_id}})
    check(
        "  房主清空白板广播",
        any(m.get("type") == "whiteboard.cleared" and m.get("channel_id") == main_channel_id for m in s_ws.sent),
        str(s_ws.sent),
    )

    # 清理注入的 peers，避免影响后续连接
    room_peers.clear()

strokes_after = client.get(
    f"/api/v1/classrooms/{room_id}/channels/{main_channel_id}/strokes", headers=teacher_headers
).json()["data"]
check("  清屏后白板为空", len(strokes_after) == 0, str(strokes_after))

# ---------- 聊天记录 / 成员 / 重命名 / 退出 / 删除 ----------
response = client.get(f"/api/v1/classrooms/{room_id}/messages", headers=teacher_headers)
check(
    "房主读取全部聊天记录",
    response.status_code == 200 and len(response.json()["data"]) == 2,
    response.text[:150],
)

response = client.get(f"/api/v1/classrooms/{room_id}/members", headers=teacher_headers)
check(
    "成员列表含房主与学生",
    response.status_code == 200
    and len(response.json()["data"]) == 2
    and any(m["permission"] == "host" for m in response.json()["data"])
    and any(m["permission"] == "participant" for m in response.json()["data"]),
    response.text[:150],
)

response = client.patch(
    f"/api/v1/classrooms/{room_id}",
    json={"name": "高一数学·函数专班", "code": ""},
    headers=teacher_headers,
)
check(
    "房主重命名并取消口令",
    response.status_code == 200
    and response.json()["data"]["name"] == "高一数学·函数专班"
    and not response.json()["data"]["has_code"],
    response.text[:150],
)

response = client.delete(f"/api/v1/classrooms/channels/{new_channel_id}", headers=teacher_headers)
check("房主删除频道", response.status_code == 200, response.text[:150])

response = client.post(f"/api/v1/classrooms/{room_id}/leave", headers=new_headers)
check("学生退出教室", response.status_code == 200, response.text[:150])
check(
    "  退出后已加入列表清空",
    len(client.get("/api/v1/classrooms/joined", headers=new_headers).json()["data"]) == 0,
)

response = client.post(f"/api/v1/classrooms/{room_id}/join", headers=new_headers)
check("取消口令后可直接进入", response.status_code == 200, response.text[:150])

response = client.delete(f"/api/v1/classrooms/{room_id}", headers=teacher_headers)
check("房主删除教室", response.status_code == 200, response.text[:150])
check(
    "  删除后详情 404",
    client.get(f"/api/v1/classrooms/{room_id}", headers=teacher_headers).status_code == 404,
)

print("\n全部冒烟测试通过。")
