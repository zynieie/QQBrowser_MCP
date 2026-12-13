# -*- coding: utf-8 -*-
"""tests/test_account_switch.py
网站快捷换号（`网站快捷换号/`）的单元测试。

覆盖:
  · vault: DPAPI 往返、密文里不含明文、label 禁路径穿越
  · switcher: 作用域匹配、身份键、CookieParam 转换、计划只动作用域内 cookie、
              人读输出绝不含 value、apply 顺序（先写后删）

不连真实浏览器，全部用假 CDP / 假 cookie。
所有测试均为零参数函数，pytest 与 tests/_runner.py 双路径可跑。
"""
import os
import sys
import tempfile
import uuid
from contextlib import contextmanager

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, '网站快捷换号'))

import switcher as S  # noqa: E402
import vault as V  # noqa: E402

# 运行时随机生成：仓库里不保留任何写死的「凭据样」字面量
SECRET = 'fake_' + uuid.uuid4().hex


def ck(name, domain, value='v', path='/', **kw):
    c = {'name': name, 'domain': domain, 'path': path, 'value': value,
         'secure': True, 'httpOnly': False, 'session': True, 'expires': -1}
    c.update(kw)
    return c


class FakeCDP:
    def __init__(self, pages=None):
        self.calls = []
        self._pages = pages or []

    def send(self, method, params=None, session_id=None):
        self.calls.append((method, params, session_id))
        return {}

    def pages(self):
        return self._pages

    def attach(self, target_id):
        return 'SID-' + target_id

    def detach(self, session_id):
        self.calls.append(('Target.detachFromTarget', {'sessionId': session_id}, None))
        return {}


@contextmanager
def tmp_vault():
    """把 vault 存储目录指到临时目录（不用 fixture，保证 _runner 也能跑）。"""
    old = V.ACCOUNTS_DIR
    with tempfile.TemporaryDirectory() as d:
        V.ACCOUNTS_DIR = d
        try:
            yield d
        finally:
            V.ACCOUNTS_DIR = old


# ---------------- vault ----------------

def test_vault_roundtrip_and_ciphertext_has_no_plaintext():
    payload = {'label': 'a', 'domains': ['x.com'], 'cookies': [ck('k', 'x.com', SECRET)]}
    with tmp_vault():
        path = V.save('a', payload)
        raw = open(path, 'rb').read()
        assert SECRET.encode() not in raw, '密文里出现了明文 value'
        assert b'domains' not in raw, '密文里出现了明文结构'
        assert V.load('a') == payload


def test_vault_list_and_remove():
    with tmp_vault():
        V.save('one', {'label': 'one', 'cookies': []})
        V.save('two', {'label': 'two', 'cookies': []})
        assert V.list_labels() == ['one', 'two']
        assert V.remove('one') is True
        assert V.remove('one') is False
        assert V.list_labels() == ['two']


def test_vault_label_blocks_path_traversal():
    assert '/' not in V.safe_label('../../evil')
    assert '\\' not in V.safe_label('..\\..\\evil')
    with tmp_vault() as d:
        p = V.path_for('../../evil')
        assert os.path.dirname(os.path.abspath(p)) == os.path.abspath(d)
        with pytest.raises(V.VaultError):
            V.safe_label('   ')
        V.save('../../evil', {'label': 'x', 'cookies': []})   # 不应逃出 accounts/
        files = os.listdir(d)
        assert len(files) == 1, '应在 accounts/ 内恰好生成一个文件，且不创建子目录'
        assert os.path.isfile(os.path.join(d, files[0]))
        assert os.sep not in files[0] and '/' not in files[0] and '\\' not in files[0]


def test_vault_load_missing_raises():
    with tmp_vault():
        with pytest.raises(V.VaultError):
            V.load('nope')


# ---------------- switcher: 作用域与身份 ----------------

def test_in_scope():
    assert S.in_scope('bilibili.com', ['bilibili.com'])
    assert S.in_scope('.bilibili.com', ['bilibili.com'])
    assert S.in_scope('www.bilibili.com', ['bilibili.com'])
    assert not S.in_scope('evilbilibili.com', ['bilibili.com'])
    assert not S.in_scope('bilibili.com.evil.net', ['bilibili.com'])
    assert not S.in_scope('other.com', ['bilibili.com'])
    assert S.in_scope('a.com', ['b.com', 'a.com'])


def test_cookie_key_is_name_domain_path():
    a = ck('BDUSS', '.baidu.com', path='/')
    b = ck('BDUSS', 'pan.baidu.com', path='/')
    c = ck('BDUSS', '.baidu.com', path='/sub')
    assert S.cookie_key(a) != S.cookie_key(b)
    assert S.cookie_key(a) != S.cookie_key(c)
    assert S.cookie_key(a) == S.cookie_key(ck('BDUSS', 'baidu.com'))


def test_to_param_session_cookie_omits_expires():
    p = S.to_param(ck('s', 'x.com', session=True, expires=-1))
    assert 'expires' not in p
    assert p['path'] == '/'
    q = S.to_param(ck('p', 'x.com', session=False, expires=1893456000))
    assert q['expires'] == 1893456000


def test_to_param_drops_unknown_and_none_fields():
    c = ck('k', 'x.com', sameSite=None, priority='Medium')
    c['size'] = 123
    c['session'] = True
    p = S.to_param(c)
    assert 'size' not in p and 'session' not in p
    assert 'sameSite' not in p
    assert p['priority'] == 'Medium'


def test_expire_param_blanks_value_and_sets_past_expiry():
    p = S.expire_param(ck('k', 'x.com', SECRET))
    assert p['value'] == ''
    assert p['expires'] == 1


# ---------------- switcher: 计划 ----------------

def test_build_plan_only_touches_scope():
    current = [
        ck('BDUSS', '.baidu.com', 'old'),
        ck('STOKEN', '.baidu.com', 'old'),
        ck('SESSDATA', '.bilibili.com', 'keep'),
        ck('unrelated', 'other.com', 'keep'),
    ]
    snapshot = [ck('BDUSS', '.baidu.com', 'new'), ck('NEWKEY', '.baidu.com', 'new')]
    plan = S.build_plan(current, snapshot, ['baidu.com'])

    assert plan['stats']['scope_now'] == 2
    assert plan['stats']['to_set'] == 2
    assert plan['stats']['to_expire'] == 1
    assert plan['stats']['untouched'] == 2

    expired_names = {c['name'] for c in plan['expire']}
    assert expired_names == {'STOKEN'}
    set_names = {c['name'] for c in plan['set']}
    assert set_names == {'BDUSS', 'NEWKEY'}
    for c in plan['set'] + plan['expire']:
        assert S.in_scope(c['domain'], ['baidu.com'])


def test_build_plan_expires_nothing_when_snapshot_is_superset():
    current = [ck('A', 'x.com')]
    plan = S.build_plan(current, [ck('A', 'x.com'), ck('B', 'x.com')], ['x.com'])
    assert plan['stats']['to_expire'] == 0


def test_diff_names_reports_missing_and_extra():
    current = [ck('A', 'x.com'), ck('EXTRA', 'x.com'), ck('Z', 'other.com')]
    snapshot = [ck('A', 'x.com'), ck('MISS', 'x.com')]
    d = S.diff_names(current, snapshot, ['x.com'])
    assert d['matched'] == 1
    assert any('MISS' in x for x in d['missing'])
    assert any('EXTRA' in x for x in d['extra'])
    assert not any('Z@other.com' in x for x in d['extra'])


# ---------------- switcher: 绝不出明文 ----------------

def test_describe_and_summarize_never_leak_value():
    c = ck('BDUSS', '.baidu.com', SECRET)
    assert SECRET not in S.describe(c)
    assert 'BDUSS' in S.describe(c)

    plan = S.build_plan([c], [ck('BDUSS', '.baidu.com', SECRET)], ['baidu.com'])
    text = '\n'.join(S.summarize(plan))
    assert SECRET not in text


# ---------------- switcher: 写入顺序与页面匹配 ----------------

def test_apply_plan_writes_then_expires():
    cdp = FakeCDP()
    plan = S.build_plan([ck('OLD', 'x.com')],
                        [ck('NEW', 'x.com')], ['x.com'])
    res = S.apply_plan(cdp, plan)
    assert res == {'written': 1, 'expired': 1}
    methods = [m for m, _, _ in cdp.calls]
    assert methods == ['Storage.setCookies', 'Storage.setCookies']
    first, second = cdp.calls[0][1]['cookies'], cdp.calls[1][1]['cookies']
    assert first[0]['name'] == 'NEW'          # 先写
    assert second[0]['name'] == 'OLD'         # 后删
    assert second[0]['expires'] == 1


def test_apply_plan_skips_empty_side():
    cdp = FakeCDP()
    plan = S.build_plan([ck('A', 'x.com')], [ck('A', 'x.com')], ['x.com'])
    res = S.apply_plan(cdp, plan)
    assert res == {'written': 1, 'expired': 0}
    assert len(cdp.calls) == 1


def test_matching_pages_only_http_and_in_scope():
    pages = [
        {'id': '1', 'url': 'https://www.bilibili.com/video/1'},
        {'id': '2', 'url': 'http://bilibili.com'},
        {'id': '3', 'url': 'https://other.com/x'},
        {'id': '4', 'url': 'chrome://bookmarks'},
        {'id': '5', 'url': 'https://bilibili.com:8443/x'},
    ]
    hits = S.matching_pages(FakeCDP(pages), ['bilibili.com'])
    assert {p['id'] for p in hits} == {'1', '2', '5'}


def test_reload_pages_attaches_and_detaches():
    cdp = FakeCDP([{'id': '9', 'url': 'https://x.com/a'}])
    n = S.reload_pages(cdp, cdp.pages())
    assert n == 1
    assert ('Page.reload', {'ignoreCache': False}, 'SID-9') in cdp.calls
    assert any(m == 'Target.detachFromTarget' for m, _, _ in cdp.calls)
