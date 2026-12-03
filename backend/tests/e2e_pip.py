"""双流画中画（摄像头+屏幕共享共存）端到端验证。"""
from playwright.sync_api import sync_playwright

BASE = 'http://127.0.0.1:8000'


def login(page, uid):
    page.goto(f'{BASE}/login', wait_until='networkidle')
    page.fill('input[placeholder="请输入注册时设定的 UID"]', uid)
    page.fill('input[placeholder="请输入密码"]', 'Browser@2026')
    page.get_by_text('登录课堂', exact=True).click()
    page.wait_for_timeout(1500)


def enter_room(page):
    page.goto(f'{BASE}/classroom/1', wait_until='networkidle')
    page.wait_for_timeout(3000)


def tile_info(page):
    return page.evaluate('''() => {
        const tiles = [...document.querySelectorAll('.videos > *')].filter(e => e.className.toString().match(/tile/i) || e.querySelector('video'));
        return tiles.map(t => ({
            label: (t.innerText || '').trim().split('\\n')[0].slice(0, 24),
            hasVideo: !!t.querySelector('video'),
            videoReady: t.querySelector('video') ? t.querySelector('video').readyState : -1,
            videoW: t.querySelector('video') ? t.querySelector('video').videoWidth : 0,
        }));
    }''')


def main():
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
        ctx_t = b.new_context(viewport={'width': 1440, 'height': 900})
        t = ctx_t.new_page()
        t_err = []
        t.on('pageerror', lambda e: t_err.append(str(e)))
        t.on('console', lambda m: t_err.append('console:' + m.text) if m.type == 'error' else None)

        print('=== 教师：登录 → 进教室（房主自动开播 fake 摄像头） ===')
        login(t, 'browser_teacher')
        enter_room(t)
        print('教师 tiles:', tile_info(t))

        print('=== 教师：开启屏幕共享 ===')
        t.locator('button[title="共享屏幕"]').click()
        t.wait_for_timeout(2500)
        print('教师 tiles(共享后):', tile_info(t))
        t.screenshot(path='tests/e2e_shots/09_teacher_camera_plus_screen.png')

        print('=== 学生：登录 → 进教室 ===')
        ctx_s = b.new_context(viewport={'width': 1440, 'height': 900})
        s = ctx_s.new_page()
        s_err = []
        s.on('pageerror', lambda e: s_err.append(str(e)))
        s.on('console', lambda m: s_err.append('console:' + m.text) if m.type == 'error' else None)
        roster_msgs = []

        def on_ws(ws):
            ws.on('framereceived', lambda f, _ws=ws: roster_msgs.append(str(f)))

        s.on('websocket', on_ws)
        login(s, 'browser_student')
        enter_room(s)
        s.wait_for_timeout(3000)  # 等待 ICE 建连
        print('学生 tiles:', tile_info(s))
        # 解析最后一帧 roster，看 teacher 是否重复
        import json as _json
        last_roster = None
        for f in reversed(roster_msgs):
            try:
                d = _json.loads(f) if isinstance(f, str) and f.startswith('{') else None
            except Exception:
                continue
            if d and d.get('type') == 'presence.roster':
                last_roster = d
                break
        if last_roster:
            peers = last_roster['peers']
            print('roster 人数:', len(peers), '条目:', [(p['uid'], p.get('published_camera'), p.get('published_screen')) for p in peers])
        else:
            print('roster 帧未捕获（frames 为二进制时）, 原始帧数:', len(roster_msgs))
        s.screenshot(path='tests/e2e_shots/10_student_pip_view.png')

        print('=== 学生举手 → 教师批准 → 学生连麦 ===')
        s.get_by_role('button', name='✋ 举手').click()
        s.wait_for_timeout(1200)
        t.get_by_text('批准', exact=True).click()
        t.wait_for_timeout(1500)
        s.get_by_text('连麦', exact=True).click()
        s.wait_for_timeout(3500)
        print('学生 tiles(连麦后):', tile_info(s))
        print('教师 tiles(学生连麦后):', tile_info(t))
        # 深度 dump：学生端每个 tile 的完整文本
        print('学生端 tile 全文:', s.evaluate(
            '''() => [...document.querySelectorAll('.videos > *')].map(t => t.innerText.trim().replace(/\\n/g, ' | ').slice(0, 50))'''))
        print('学生端成员栏:', s.evaluate(
            '''() => { const el = document.querySelector('aside'); return el ? el.innerText.trim().replace(/\\n/g, ' | ').slice(0, 260) : 'n/a'; }'''))
        s.screenshot(path='tests/e2e_shots/11_student_publish_pip.png')
        t.wait_for_timeout(500)
        t.screenshot(path='tests/e2e_shots/12_teacher_sees_student_pip.png')

        print('errors(T):', t_err[:4])
        print('errors(S):', s_err[:4])


if __name__ == '__main__':
    main()
