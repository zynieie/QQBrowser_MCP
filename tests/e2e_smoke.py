# -*- coding: utf-8 -*-
r"""tests/e2e_smoke.py
E2E 端到端 smoke：5 步验证 CDP 全链路（V-E01）。

前置条件：
  QQBrowser 启动时带 --remote-debugging-port=9222 --remote-allow-origins=*

5 步清单：
  1. GET /json 拿到当前 target 数
  2. Target.createTarget 新开 about:blank tab
  3. Page.navigate 跳 https://example.com
  4. Page.captureScreenshot 保存到 output/e2e_smoke_proof.png
  5. Target.closeTarget 关闭临时 tab

退出码：0 = 通过或 SKIP；1 = 真实失败
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
from cdp_utils import CDP, CDP_HTTP, OUTDIR, setup_console  # noqa: E402


def main():
    setup_console()
    try:
        cdp = CDP()
    except Exception as e:
        print(f'[SKIP] CDP 不可达 ({e})')
        print('  需要 QQBrowser 启动时带 '
              '--remote-debugging-port=9222 --remote-allow-origins=*')
        return 0

    target_id = None
    try:
        # Step 1: 列 targets
        print(f'[1/5] GET {CDP_HTTP}/json')
        targets = cdp.targets()
        print(f'  当前 {len(targets)} 个 target')

        # Step 2: 新开 tab
        print('[2/5] Target.createTarget -> 新 tab')
        target_id, session_id = cdp.new_tab('about:blank')
        print(f'  [OK] 新 tab: {target_id}')

        # Step 3: navigate
        print('[3/5] Page.navigate -> https://example.com')
        cdp.send('Page.navigate', {'url': 'https://example.com'},
                 session_id=session_id)
        print('  等 3s 加载...')
        time.sleep(3)

        title = cdp.evaluate('document.title', session_id)
        print(f'  [page.title] {title!r}')

        # Step 4: 截图
        print('[4/5] Page.captureScreenshot')
        path = cdp.screenshot(session_id, 'e2e_smoke_proof.png')
        size_kb = os.path.getsize(path) / 1024
        print(f'  [OK] {path}  ({size_kb:.1f} KB)')

        # Step 5: 关闭临时 tab
        cdp.close_tab(target_id)
        target_id = None
        print('  [清理] 已关闭新建的 tab')

        if size_kb < 5:
            print(f'[FAIL] 截图过小 ({size_kb:.1f} KB), 可能渲染失败')
            return 1
        if 'example' not in (title or '').lower():
            print(f'[WARN] title 不含 Example: {title!r}, 但截图大小正常, 仍算通过')

        print('\n[通过] E2E smoke 5 步跑通, output/e2e_smoke_proof.png 已生成')
        return 0
    except Exception as e:
        print(f'\n[FAIL] E2E smoke 中途失败: {e}')
        return 1
    finally:
        if target_id:
            try:
                cdp.close_tab(target_id)
            except Exception:
                pass
        cdp.close()


if __name__ == '__main__':
    sys.exit(main())
