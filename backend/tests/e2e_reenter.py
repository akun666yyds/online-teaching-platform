"""进出教室状态错乱修复验证：教师刷新页面重进，学生端媒体流应自动恢复。"""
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
            ready: t.querySelector('video') ? t.querySelector('video').readyState : -1,
            w: t.querySelector('video') ? t.querySelector('video').videoWidth : 0,
        }));
    }''')


def main():
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp('http://127.0.0.1:9222')

        ctx_t = b.new_context(viewport={'width': 1440, 'height': 900})
        t = ctx_t.new_page()
        print('=== 教师：登录 → 进教室 → 推流+共享 ===')
        login(t, 'browser_teacher')
        enter_room(t)
        t.locator('button[title="共享屏幕"]').click()
        t.wait_for_timeout(2500)
        print('教师 tiles:', tile_info(t))

        ctx_s = b.new_context(viewport={'width': 1440, 'height': 900})
        s = ctx_s.new_page()
        login(s, 'browser_student')
        enter_room(s)
        s.wait_for_timeout(3000)
        print('学生 tiles(进入后):', tile_info(s))

        print('=== 教师 F5 刷新（模拟进出教室重连） ===')
        t.reload(wait_until='networkidle')
        t.wait_for_timeout(6000)  # 等自动重推流 + ICE 建连
        print('教师 tiles(刷新后):', tile_info(t))
        s.wait_for_timeout(2000)
        tiles_s = tile_info(s)
        print('学生 tiles(教师刷新后):', tiles_s)
        # 刷新后教师屏幕共享必然丢失（getDisplayMedia 是用户手势），学生端应恢复 ≥1 路远端流（摄像头）
        ok_refresh = len([x for x in tiles_s if x['ready'] == 4 and x['w'] > 0]) >= 1
        print('[教师刷新后学生端媒体恢复]', ok_refresh)
        s.screenshot(path='tests/e2e_shots/13_student_after_teacher_reload.png')

        print('=== 学生离开 → 重新进入 ===')
        s.goto(f'{BASE}/home', wait_until='networkidle')
        s.wait_for_timeout(1200)
        t.wait_for_timeout(1500)
        print('教师 tiles(学生离开后):', tile_info(t))
        enter_room(s)
        s.wait_for_timeout(4000)
        tiles_s2 = tile_info(s)
        print('学生 tiles(重进后):', tiles_s2)
        ok_reenter = len([x for x in tiles_s2 if x['ready'] == 4 and x['w'] > 0]) >= 1
        print('[学生重进后媒体恢复]', ok_reenter)
        s.screenshot(path='tests/e2e_shots/14_student_reenter.png')
        t.wait_for_timeout(500)
        t.screenshot(path='tests/e2e_shots/15_teacher_after_reenter.png')


if __name__ == '__main__':
    main()
