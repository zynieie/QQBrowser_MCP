# -*- coding: utf-8 -*-
"""tests/_runner.py
迷你测试 runner：不依赖 pytest 的收集机制，直接 importlib 加载测试文件，
调所有 test_* 函数，把 pytest.raises 转 try/except。

用法:
  python tests/_runner.py

注: 2026-11-27 起 pytest 已可正常收集（旧版崩溃是 cdp_utils import 时
改写 sys.stdout 导致），本 runner 保留作为第二条独立验证路径。
"""
import sys, os, traceback, importlib.util

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC_DIR = os.path.join(PROJECT_ROOT, 'src')
TESTS_DIR = os.path.join(PROJECT_ROOT, 'tests')
os.chdir(PROJECT_ROOT)
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, TESTS_DIR)


class RaisesContext:
    def __init__(self, exc_type):
        self.exc_type = exc_type

    def __enter__(self):
        self._exc = None
        return self

    def __exit__(self, exc_type_, exc_val, exc_tb):
        if exc_val is None:
            raise AssertionError('pytest.raises 没捕获到任何异常')
        if not isinstance(exc_val, self.exc_type):
            return False
        self._exc = exc_val
        return True


def _patched_raises(exc_type):
    return RaisesContext(exc_type)


import pytest
pytest.raises = _patched_raises


def _load_module_from_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


results = []
total_pass = 0
total_fail = 0

TEST_FILES = [
    ('test_cdp_protocol', 'test_cdp_protocol.py'),
    ('test_cdp_helpers', 'test_cdp_helpers.py'),
    ('test_skill_coverage', 'test_skill_coverage.py'),
    ('test_account_switch', 'test_account_switch.py'),
]

for short_name, fname in TEST_FILES:
    path = os.path.join(TESTS_DIR, fname)
    try:
        mod = _load_module_from_file(short_name, path)
    except Exception as e:
        results.append((short_name, '<module>', f'IMPORT_FAIL: {e}'))
        total_fail += 1
        continue

    funcs = [(n, getattr(mod, n)) for n in dir(mod) if n.startswith('test_') and callable(getattr(mod, n))]
    for fname_, fn in funcs:
        try:
            fn()
            results.append((short_name, fname_, 'PASS'))
            total_pass += 1
        except Exception as e:
            tb_last = traceback.format_exc().strip().splitlines()
            err_short = tb_last[-1] if tb_last else str(e)
            results.append((short_name, fname_, f'FAIL: {err_short}'))
            total_fail += 1


print('=' * 70)
print('QQBrowser MCP 单元测试结果 (绕开 pytest I/O bug)')
print('=' * 70)
for short, name, status in results:
    icon = '[OK]  ' if status == 'PASS' else '[FAIL]'
    print(f'{icon} {short}::{name}')
    if not status.startswith('PASS'):
        print(f'         {status[:300]}')

print('=' * 70)
print(f'总计: PASS={total_pass}  FAIL={total_fail}  TOTAL={total_pass + total_fail}')
print('=' * 70)

sys.exit(0 if total_fail == 0 else 1)