# -*- coding: utf-8 -*-
"""tests/test_skill_coverage.py
元测试：扫描运行时代码，生成 CDP 能力覆盖矩阵，并检查 README 承诺是否落地。

扫描范围: src/*.py + mcp_server.py（V-G04 后的运行时代码）
关联验收项: V-M01 / V-M02 / V-G01 / V-G02 / V-G03 / V-G04

输出:
  - tests/coverage.json      完整覆盖矩阵
  - pytest stdout            缺口清单（人读友好）
"""
import json
import os
import re

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC_DIR = os.path.join(PROJECT_ROOT, 'src')
COVERAGE_FILE = os.path.join(os.path.dirname(__file__), 'coverage.json')

# 只认 CDP 的已知 domain，避免把 JS 里的 AMap.Map / videojs.players 误算进来
CDP_DOMAINS = {
    'Target', 'Page', 'Runtime', 'Network', 'Storage',
    'DOM', 'Input', 'Emulation', 'Browser', 'Log', 'Fetch',
}
CDP_PATTERN = re.compile(r"""['"]([A-Z][a-zA-Z]+)\.([a-zA-Z]+)['"]""")

# README 承诺的 6 项能力 → 对应的 CDP 命令
README_PROMISED = {
    'Target.createTarget': '新开 tab',
    'Page.navigate': '跳 URL',
    'Page.captureScreenshot': '截图',
    'Runtime.evaluate': 'JS 注入',
    'Storage.getCookies': '读 cookie',
    'Network.setCookie': '写 cookie',
}

# 明确未实现的替代路线（V-G03）：Playwright 点击 → CDP Input.dispatchMouseEvent
KNOWN_GAP_COMMANDS = {
    'Input.dispatchMouseEvent': '真实鼠标点击（V-G03 未解决）',
}


def scan_files():
    files = [os.path.join(SRC_DIR, n)
             for n in sorted(os.listdir(SRC_DIR)) if n.endswith('.py')]
    files.append(os.path.join(PROJECT_ROOT, 'mcp_server.py'))
    return files


def scan_coverage():
    """扫描运行时代码，返回 {Domain.method: [filename, ...]}"""
    coverage = {}
    for path in scan_files():
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        for m in CDP_PATTERN.finditer(content):
            if m.group(1) not in CDP_DOMAINS:
                continue
            key = f'{m.group(1)}.{m.group(2)}'
            coverage.setdefault(key, set()).add(os.path.basename(path))
    return {k: sorted(v) for k, v in coverage.items()}


def test_coverage_matrix():
    """V-M01: 覆盖矩阵自动生成，写入 coverage.json"""
    coverage = scan_coverage()
    assert len(coverage) >= 7, f'覆盖率异常低: 仅 {len(coverage)} 项 CDP 命令'
    for cmd in ('Target.createTarget', 'Page.captureScreenshot',
                'Runtime.evaluate', 'Storage.getCookies'):
        assert cmd in coverage, f'缺少 {cmd}'
    with open(COVERAGE_FILE, 'w', encoding='utf-8') as f:
        json.dump(coverage, f, ensure_ascii=False, indent=2, sort_keys=True)
    print(f'\n[coverage.json] 已写 {len(coverage)} 项 CDP 命令, 路径 {COVERAGE_FILE}')


def test_readme_gap_detection():
    """V-M02: README 承诺的能力必须都能在代码里找到；已知缺口单独断言"""
    coverage = scan_coverage()
    gaps = [(cmd, desc) for cmd, desc in README_PROMISED.items()
            if not coverage.get(cmd)]
    assert not gaps, f'README 承诺但代码未实现: {gaps}'

    # V-G03 仍未解决：Input.dispatchMouseEvent 不应出现（出现了说明该更新文档）
    unexpected = [cmd for cmd in KNOWN_GAP_COMMANDS if cmd in coverage]
    assert not unexpected, (
        f'{unexpected} 已实现，请同步更新 README/SKILL 的 V-G03 状态')

    print('\n[能力清单] README 承诺的 6 项能力均已在代码中出现:')
    for cmd, desc in README_PROMISED.items():
        print(f'  - {cmd} ({desc}) <- {", ".join(coverage[cmd])}')
    print(f'[已知缺口] {", ".join(KNOWN_GAP_COMMANDS)} 仍未实现（V-G03）')


def test_no_cdp_send_duplication():
    """V-G04: cdp_send 只允许在 src/cdp_utils.py 中定义一次（含 tests/）"""
    tests_dir = os.path.dirname(os.path.abspath(__file__))
    paths = scan_files() + [os.path.join(tests_dir, n)
                            for n in sorted(os.listdir(tests_dir))
                            if n.endswith('.py')]
    for extra in ('网站快捷换号', os.path.join('外置插件', 'tools')):
        d = os.path.join(PROJECT_ROOT, extra)
        if os.path.isdir(d):
            paths += [os.path.join(d, n)
                      for n in sorted(os.listdir(d))
                      if n.endswith('.py')]
    files_with_def = []
    for path in paths:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        if re.search(r'^def cdp_send\s*\(', content, re.MULTILINE):
            files_with_def.append(os.path.basename(path))
    assert files_with_def == ['cdp_utils.py'], (
        f'cdp_send 重复定义于 {files_with_def}，应只在 src/cdp_utils.py')
