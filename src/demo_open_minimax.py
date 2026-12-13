# -*- coding: utf-8 -*-
"""演示: 用纯 CDP 接管 QQ 浏览器, 打开 MiniMax 官网, 截图证明
绕开 Playwright 协议握手问题, 用 websocket-client 直接发 CDP 命令.

CDP 协议实现统一在 src/cdp_utils.py（V-G04），本脚本只保留业务流程。
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_utils import CDP, CDP_HTTP, setup_console  # noqa: E402


def main():
    setup_console()
    print('=' * 70)
    print('纯 CDP 路线: 接管 QQ 浏览器, 打开 MiniMax 官网')
    print('=' * 70)

    cdp = CDP()
    try:
        # 1. 列 targets
        print(f'\n[1/5] GET {CDP_HTTP}/json')
        targets = cdp.targets()
        print(f'  当前 {len(targets)} 个 target:')
        for t in targets[:5]:
            print(f'    - {t.get("type", "?")}  {t.get("url", "")[:60]}  '
                  f'title={t.get("title", "")[:30]!r}')

        # 2. 拿 browser-level ws endpoint
        print('\n[2/5] GET http://localhost:9222/json/version')
        print(f'  [OK] {cdp.ws.url if hasattr(cdp.ws, "url") else "已连接 browser-level WS"}')

        # 3. 创建新 target (新 tab)
        print('\n[3/5] Target.createTarget')
        new_target_id, session_id = cdp.new_tab('about:blank')
        print(f'  [OK] 新 tab: {new_target_id}')
        print(f'  [OK] sessionId: {session_id}')

        # 4. navigate 到 MiniMax 官网
        url = 'https://minimaxi.com'
        print(f'\n[4/5] Page.navigate  ->  {url}')
        nav_result = cdp.send('Page.navigate', {'url': url}, session_id=session_id)
        print(f'  [OK] {nav_result}')

        print('  等 5s 加载...')
        time.sleep(5)

        page_info = cdp.evaluate('document.title + " ||| " + location.href', session_id)
        print(f'  [page] {page_info}')
        h1 = cdp.evaluate('document.querySelector("h1")?.innerText || "(无 h1)"', session_id)
        print(f'  [h1]   {h1}')

        # 5. 截图 (cdp_utils.OUTDIR = 项目根/output)
        print('\n[5/5] Page.captureScreenshot')
        out = cdp.screenshot(session_id, 'minimax_open_proof.png')
        print(f'  [OK] 已保存: {out}')

        # 关闭这个临时 tab (避免污染用户的浏览器)
        try:
            cdp.close_tab(new_target_id)
            print('  [清理] 已关闭新建的 tab')
        except Exception as e:
            print(f'  [清理失败] {e}')

        print('\n[完成] QQ 浏览器已被接管, minimax 官网已打开并截图')
    finally:
        cdp.close()


if __name__ == '__main__':
    main()
