"""账号回收后台任务（asyncio 原生，无额外调度依赖）。"""
from __future__ import annotations

import asyncio
import logging

from app.config import settings
from app.database import SessionLocal
from app.services.account_retention import reclaim_inactive_accounts

logger = logging.getLogger(__name__)


def _run_once() -> None:
    db = SessionLocal()
    try:
        result = reclaim_inactive_accounts(db)
        if result["reclaimed"]:
            logger.warning(
                "账号回收：本次回收 %s 个 - %s",
                result["reclaimed"],
                ", ".join(result["uids"]),
            )
        else:
            logger.info("账号回收：本次无需回收（阈值 %s 天）", settings.ACCOUNT_IDLE_DAYS)
    finally:
        db.close()


async def retention_loop() -> None:
    await asyncio.sleep(settings.RETENTION_STARTUP_DELAY_SECONDS)
    while True:
        try:
            await asyncio.to_thread(_run_once)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - 后台任务不能因为单次失败而退出
            logger.exception("账号回收任务执行失败")
        await asyncio.sleep(settings.RETENTION_INTERVAL_SECONDS)
