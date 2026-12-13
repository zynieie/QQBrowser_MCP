# -*- coding: utf-8 -*-
r"""tests/e2e_l1_demo.py
L1 流程验收：复现 demo_open_minimax 的核心 5 步（V-E02）。

用 https://example.com 替代 minimaxi.com，稳定且不污染浏览器历史。

通过条件：
  - 所有 CDP 调用无异常
  - 截图文件存在且 > 5KB
  - document.title 含 'Example'
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
from cdp_utils import CDP, CDP_HTTP, setup_console  # noqa: E402


def main():
    setup_console()
    try:
        cdp = CDP()
    except Exception as e:
        print(f'[SKIP] CDP 不可达 ({e})')
        return 0

    target_id = None
    try:
        print('=' * 70)
        print('L1 demo 流程复现: 开 tab → 跳 example.com → 拿 title/h1 → 截图 → 关闭')
        print('=' * 70)

        print(f'[1/5] {CDP_HTTP}/json: {len(cdp.targets())} 个 target')

        target_id, session_id = cdp.new_tab('about:blank')
        print(f'[2/5] 新 tab: {target_id}')

        url = 'https://example.com'
        cdp.send('Page.navigate', {'url': url}, session_id=session_id)
        print(f'[3/5] navigated to {url}')
        time.sleep(3)

        page_info = cdp.evaluate('document.title + " ||| " + location.href', session_id)
        h1 = cdp.evaluate('document.querySelector("h1")?.innerText || "(无 h1)"', session_id)
        print(f'  [page] {page_info}')
        print(f'  [h1]   {h1}')

        path = cdp.screenshot(session_id, 'e2e_l1_demo_proof.png')
        size = os.path.getsize(path)
        print(f'[4/5] 截图: {path}  ({size / 1024:.1f} KB)')

        cdp.close_tab(target_id)
        target_id = None
        print('[5/5] 已关闭临时 tab')

        assert size > 5 * 1024, f'截图过小: {size} bytes'
        assert 'Example' in (page_info or ''), f'title 不含 Example: {page_info!r}'
        print('\n[通过] L1 demo 流程 5 步 OK, output/e2e_l1_demo_proof.png 已生成')
        return 0
    except Exception as e:
        print(f'\n[FAIL] {e}')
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
