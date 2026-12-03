"""FastAPI 应用入口。"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import app.models  # noqa: F401  确保全部数据表在 metadata 中注册
from app.api import router as api_router
from app.config import settings
from app.core.errors import AppError
from app.database import Base, engine
from app.tasks.scheduler import retention_loop
from app.ws.classroom import router as ws_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("live-teaching")

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.AUTO_CREATE_TABLES:
        await asyncio.to_thread(lambda: Base.metadata.create_all(bind=engine))
        logger.info("数据表检查完成")

    retention_task: asyncio.Task | None = None
    if settings.RETENTION_ENABLED:
        retention_task = asyncio.create_task(retention_loop(), name="account-retention")
        logger.info(
            "账号回收任务已启用：%s 天未活跃 -> 回收，每 %s 秒扫描一次",
            settings.ACCOUNT_IDLE_DAYS,
            settings.RETENTION_INTERVAL_SECONDS,
        )
    yield
    if retention_task:
        retention_task.cancel()
        with suppress(asyncio.CancelledError):
            await retention_task


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="在线教学直播平台 API · Vue3 + FastAPI + MySQL",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def error_response(code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"code": code, "message": message, "data": None},
    )


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.code, exc.message, exc.http_status)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(part) for part in first.get("loc", ())[1:]) or "参数"
    message = f"{field}：{first.get('msg', '格式不正确')}"
    return error_response("VALIDATION_ERROR", message, 422)


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    return error_response("HTTP_ERROR", str(exc.detail), exc.status_code)


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("未处理异常：%s %s", request.method, request.url.path)
    return error_response("INTERNAL_ERROR", "服务器内部错误", 500)


@app.get("/health", tags=["系统"], include_in_schema=False)
def health() -> dict:
    return {"status": "ok", "app": settings.APP_NAME}


app.include_router(api_router, prefix=settings.API_PREFIX)
app.include_router(ws_router)

# 用户上传的头像（前端开发模式也通过 Vite 代理访问后端）
AVATAR_STATIC_DIR = Path(__file__).resolve().parent / "static" / "avatars"
AVATAR_STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static/avatars", StaticFiles(directory=AVATAR_STATIC_DIR), name="avatars")

UPLOAD_STATIC_DIR = Path(__file__).resolve().parent / "static" / "uploads"
UPLOAD_STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static/uploads", StaticFiles(directory=UPLOAD_STATIC_DIR), name="uploads")

# 生产模式：若前端已构建，则由 FastAPI 一并托管（开发时用 Vite 5173）
if (FRONTEND_DIST / "index.html").exists():
    if (FRONTEND_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        root = FRONTEND_DIST.resolve()
        candidate = (root / full_path).resolve()
        if candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(root / "index.html")
