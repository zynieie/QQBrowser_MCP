# -*- coding: utf-8 -*-
"""tests/test_cdp_protocol.py
验证 src/cdp_utils.py 的 CDP 协议层。

被测代码: src/cdp_utils.py（V-G04 后全项目唯一实现）
关联验收项: V-U01 / V-U02 / V-U03 / V-I01 / V-I02

策略: 用 fake websocket，不连接真实 9222 端口。
"""
import json
import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import cdp_utils  # noqa: E402
from cdp_utils import cdp_send  # noqa: E402


class EchoWS:
    """记录发出的帧，并按最新请求 id 回一条成功响应。"""

    def __init__(self, result=None):
        self.sent = []
        self.result = {} if result is None else result

    def send(self, payload):
        self.sent.append(json.loads(payload))

    def recv(self):
        rid = self.sent[-1]["id"]
        return json.dumps({"id": rid, "result": self.result})


class ErrorWS(EchoWS):
    def recv(self):
        rid = self.sent[-1]["id"]
        return json.dumps({"id": rid,
                           "error": {"code": -32601,
                                     "message": "Method not found"}})


class FilterWS(EchoWS):
    """先回一条别人的响应，再回自己的。"""

    def __init__(self):
        super().__init__({"ok": True})
        self.calls = 0

    def recv(self):
        self.calls += 1
        if self.calls == 1:
            return json.dumps({"id": 999999, "result": {"foreign": True}})
        return json.dumps({"id": self.sent[-1]["id"], "result": self.result})


def test_cdp_send_id_increments_and_session():
    """V-U01: id 连续递增 + sessionId 透传"""
    ws = EchoWS()
    cdp_send(ws, 'Target.createTarget')
    cdp_send(ws, 'Target.attachToTarget', {'targetId': 'X'}, session_id='SID-1')
    cdp_send(ws, 'Page.enable', session_id='SID-1')

    ids = [p['id'] for p in ws.sent]
    assert ids == list(range(ids[0], ids[0] + 3)), ids
    # 第 1 次无 params/sessionId
    assert 'params' not in ws.sent[0] and 'sessionId' not in ws.sent[0]
    # 第 2、3 次带 sessionId
    assert ws.sent[1]['sessionId'] == 'SID-1'
    assert ws.sent[2]['sessionId'] == 'SID-1'
    # method 正确
    assert ws.sent[0]['method'] == 'Target.createTarget'
    assert ws.sent[1]['method'] == 'Target.attachToTarget'


def test_cdp_send_error_raises():
    """V-U02: CDP error 字段 → RuntimeError"""
    ws = ErrorWS()
    try:
        cdp_send(ws, 'Bogus.method')
    except RuntimeError as e:
        assert 'CDP error' in str(e)
        assert 'Bogus.method' in str(e)
    else:
        raise AssertionError('应当抛 RuntimeError')


def test_cdp_send_no_params_omits_field():
    """V-U03: params=None 时 payload 不带 params 字段"""
    ws = EchoWS({'ok': True})
    cdp_send(ws, 'Target.getTargets')
    payload = ws.sent[0]
    assert 'params' not in payload
    assert set(payload) == {'id', 'method'}


def test_cdp_send_filters_unrelated_messages():
    """V-I02: id 不匹配的消息要跳过，直到匹配为止"""
    ws = FilterWS()
    result = cdp_send(ws, 'Target.getTargets')
    assert result == {'ok': True}
    assert ws.calls >= 2


def test_cdp_gets_version_and_connects():
    """V-I01: CDP() 从 /json/version 取 webSocketDebuggerUrl 并连接"""
    fake_resp = MagicMock()
    fake_resp.read.return_value = (
        b'{"webSocketDebuggerUrl": '
        b'"ws://localhost:9222/devtools/browser/UUID"}')
    with patch.object(cdp_utils._OPENER, 'open', return_value=fake_resp), \
            patch('websocket.create_connection',
                  return_value=MagicMock()) as conn:
        c = cdp_utils.CDP()
        conn.assert_called_once_with(
            'ws://localhost:9222/devtools/browser/UUID', timeout=30)
        assert c.ws is conn.return_value
        c.close()
