# -*- coding: utf-8 -*-
"""浏览器端到端实验：教师/学生双端实测多频道教室（连接手动启动的 CDP Chrome）。

前置：chrome-headless-shell --remote-debugging-port=9222 已启动。
运行：python tests/e2e_browser.py teacher|student|verify
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
HERE = Path(__file__).parent
OUT = HERE / "e2e_shots"
OUT.mkdir(exist_ok=True)
STATE = HERE / "e2e_state.json"

PW = "Browser@2026"
TEACHER = {"uid": "browser_teacher", "username": "王老师", "job": "高中物理教师"}
STUDENT = {"uid": "browser_student", "username": "小博", "job": "高二学生"}
ROOM = {"name": "浏览器实验班", "code": "654321"}


def log(label: str, ok: bool, extra: str = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {extra}")


def dump(page, label: str = "") -> None:
    els = page.evaluate(
        """() => {
        const out=[];
        document.querySelectorAll('input,button').forEach(el=>{
            const t=(el.innerText||'').trim().slice(0,30);
            if (el.offsetParent !== null) out.push({tag:el.tagName,type:el.type||'',ph:el.placeholder||'',text:t});
        });
        return out;
    }"""
    )
    print(f"--- dump {label} ({page.url}) ---")
    for e in els:
        print(e)


def register(page, info: dict, role_btn_text: str) -> None:
    """注册模式填表提交；注册后若未自动登录则回登录页登录。"""
    page.goto(BASE + "/login", wait_until="networkidle")
    page.get_by_text("注册账号", exact=True).click()
    page.wait_for_timeout(400)
    page.locator("button").filter(has_text=role_btn_text).click()
    page.fill('input[placeholder="3-64 位字母数字或中文"]', info["uid"])
    page.fill('input[placeholder="留空则与 UID 相同"]', info["username"])
    page.fill('input[placeholder="至少 8 位"]', PW)
    page.fill('input[placeholder="再次输入密码"]', PW)
    page.get_by_text("创建账号", exact=True).click()
    page.wait_for_timeout(1200)


def login(page, uid: str) -> None:
    page.goto(BASE + "/login", wait_until="networkidle")
    page.fill('input[placeholder="请输入注册时设定的 UID"]', uid)
    page.fill('input[placeholder="请输入密码"]', PW)
    page.get_by_text("登录课堂", exact=True).click()
    page.wait_for_timeout(1500)


def stage_teacher() -> None:
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0]
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_viewport_size({"width": 1440, "height": 900})

        # 1. 注册教师（已存在则跳过）
        register(page, TEACHER, "创建课堂")
        if "已存在" in page.inner_text("body") or state.get("teacher_ready"):
            log("教师注册", True, "（可能已注册，走登录）")
        else:
            log("教师注册", True)
        state["teacher_ready"] = True

        # 2. 登录
        login(page, TEACHER["uid"])
        ok = "/home" in page.url
        log("教师登录跳转主页", ok, page.url)
        if not ok:
            dump(page, "login")
            return

        # 3. 主页结构
        dump(page, "teacher-home")
        page.screenshot(path=str(OUT / "01_teacher_home.png"), full_page=True)

        # 记录登录态供后续阶段复用
        token = page.evaluate("() => localStorage.getItem('access_token') || ''")
        state["teacher_token"] = token
        STATE.write_text(json.dumps(state, ensure_ascii=False))
        log("教师 token 已记录", bool(token), f"len={len(token)}")


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "teacher"
    if stage == "teacher":
        stage_teacher()
