# -*- coding: utf-8 -*-
"""tests/test_cdp_helpers.py
验证 src/cdp_utils.py 的工具层：evaluate() / wait_for_text()。

被测代码: src/cdp_utils.py（V-G04 后全项目唯一实现）
关联验收项: V-U04 / V-U05

策略: 用 FakeCDP 直接喂 Runtime.evaluate 的响应，不连真实浏览器。
"""
import os
import sys
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from cdp_utils import CDP, safe_output_name, wait_for_text  # noqa: E402


class FakeCDP(CDP):
    """绕过 __init__ 的连接，按顺序返回预设的 CDP result 对象。"""

    def __init__(self, *responses):
        self._responses = list(responses)

    def send(self, method, params=None, session_id=None):
        return self._responses.pop(0)


def test_evaluate_returns_value():
    """V-U04 分支1: result.value 存在 → 返回 value"""
    c = FakeCDP({'result': {'type': 'string', 'value': 'hello'}})
    assert c.evaluate('1+1', 'SID') == 'hello'


def test_evaluate_returns_none_for_undefined():
    """V-U04 分支2: result.type == 'undefined' → 返回 None"""
    c = FakeCDP({'result': {'type': 'undefined'}})
    assert c.evaluate('void(0)', 'SID') is None


def test_evaluate_returns_description_for_object():
    """V-U04 分支3: 对象无 value，只有 description → 返回 description"""
    c = FakeCDP({'result': {'type': 'object',
                            'description': 'Object{...}',
                            'subtype': 'error'}})
    assert c.evaluate('({})', 'SID') == 'Object{...}'


def test_evaluate_fallback_to_str():
    """V-U04 分支4: 兜底 → 返回 str(result)"""
    c = FakeCDP({'result': {'type': 'symbol'}})
    out = c.evaluate('Symbol()', 'SID')
    assert isinstance(out, str)
    assert 'symbol' in out


def test_evaluate_exception_details():
    """V-U04 附加分支: exceptionDetails → 返回 __error__ 字典"""
    c = FakeCDP({'exceptionDetails': {'text': 'ReferenceError: x is not defined'}})
    out = c.evaluate('x', 'SID')
    assert isinstance(out, dict)
    assert '__error__' in out


def test_wait_for_text_immediate_match():
    """V-U05 正常分支: 首次 evaluate 就命中"""
    c = MagicMock()
    c.evaluate.return_value = True
    assert wait_for_text(c, 'SID', 'Free', timeout=1, interval=0.01) is True
    assert c.evaluate.call_count == 1


def test_wait_for_text_timeout_returns_false():
    """V-U05 超时分支: 始终不匹配 → False"""
    c = MagicMock()
    c.evaluate.return_value = False
    assert wait_for_text(c, 'SID', 'NEVER_MATCH', timeout=0.2,
                         interval=0.05) is False
    assert c.evaluate.call_count >= 2


def test_wait_for_text_swallows_exceptions():
    """V-U05 异常分支: evaluate 抛异常不传播，继续重试直到超时"""
    c = MagicMock()
    c.evaluate.side_effect = RuntimeError('CDP disconnected')
    assert wait_for_text(c, 'SID', 'Free', timeout=0.2,
                         interval=0.05) is False
    assert c.evaluate.call_count >= 2


def test_safe_output_name_blocks_path_traversal():
    """位置护栏: 截图名只能是 basename，不能写出 output/"""
    assert safe_output_name('../../evil.png') == 'evil.png'
    assert safe_output_name('C:\\tmp\\x.png') == 'x.png'
    assert safe_output_name('sub/dir/y.png') == 'y.png'
    assert safe_output_name('') == 'shot.png'
    assert safe_output_name('..') == 'shot.png'
