# -*- coding: utf-8 -*-
"""
cdp_utils.py — QQBrowser MCP 的 CDP 公共层

全项目共用同一份协议实现（V-G04）：
  · cdp_send()   模块级协议函数，便于单元测试注入 fake websocket
  · CDP          浏览器级会话封装
  · wait_for_text / wait_ready / setup_console

注意：本模块 **import 时不得产生任何副作用**。
旧版在模块顶层把 sys.stdout 换成 TextIOWrapper，导致 pytest 捕获阶段
`ValueError: I/O operation on closed file`、整套测试 collected 0 items。
需要 UTF-8 控制台的脚本请在入口调用 setup_console()。
"""
import base64
import json
import os
import sys
import time
import urllib.request
from itertools import count

CDP_HTTP = "http://localhost:9222"
PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTDIR = os.path.join(PROJECT, "output")

# ⭐ 本机装了 HTTP 代理，urllib 默认会走代理，导致连 localhost 调试端口
#    全部返回 502 Bad Gateway。必须显式建一个 ProxyHandler({}) 的 opener。
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# 全局单调递增的 CDP 请求 id；cdp_send 与 CDP.send 共用，避免同一连接内撞号
_NEXT_ID = count(1)


def setup_console():
    """把 stdout/stderr 切到 UTF-8（Windows 控制台中文不乱码）。

    只应在脚本入口（main 或 __main__）调用，绝不能在 import 时调用。
    用 reconfigure 原地修改编码，不替换流对象，因此不会破坏 pytest 捕获。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def safe_output_name(name, default="shot.png"):
    """只保留文件名，禁止 ../ 或绝对路径把产物写出 output/。"""
    name = os.path.basename((name or "").replace("\\", "/"))
    if not name or name in (".", ".."):
        return default
    return name


def cdp_send(ws, method, params=None, session_id=None):
    """发送一条 CDP 命令并等待同 id 的响应；事件帧与其它响应自动跳过。"""
    rid = next(_NEXT_ID)
    payload = {"id": rid, "method": method}
    if params:
        payload["params"] = params
    if session_id:
        payload["sessionId"] = session_id
    ws.send(json.dumps(payload))
    while True:
        resp = json.loads(ws.recv())
        if resp.get("id") != rid:
            continue                       # 跳过事件与其它请求的响应
        if "error" in resp:
            raise RuntimeError(f"CDP error {method}: {resp['error']}")
        return resp.get("result", {})


class CDP:
    """一个 browser-level websocket 会话，带 id 过滤与错误抛出。"""

    def __init__(self, ws_url=None, timeout=30):
        import websocket
        if ws_url is None:
            ver = json.loads(_OPENER.open(
                f"{CDP_HTTP}/json/version", timeout=6).read())
            ws_url = ver["webSocketDebuggerUrl"]
        self.ws = websocket.create_connection(ws_url, timeout=timeout)

    def send(self, method, params=None, session_id=None):
        return cdp_send(self.ws, method, params, session_id)

    # ---- 常用封装 ----
    def targets(self):
        return json.loads(_OPENER.open(
            f"{CDP_HTTP}/json", timeout=8).read())

    def pages(self):
        return [t for t in self.targets() if t.get("type") == "page"]

    def new_tab(self, url="about:blank"):
        tid = self.send("Target.createTarget", {"url": url})["targetId"]
        sid = self.send("Target.attachToTarget",
                        {"targetId": tid, "flatten": True})["sessionId"]
        self.send("Page.enable", session_id=sid)
        self.send("Network.enable", session_id=sid)
        return tid, sid

    def attach(self, target_id):
        return self.send("Target.attachToTarget",
                         {"targetId": target_id, "flatten": True})["sessionId"]

    def detach(self, session_id):
        return self.send("Target.detachFromTarget", {"sessionId": session_id})

    def evaluate(self, expr, session_id, await_promise=False):
        r = self.send("Runtime.evaluate",
                      {"expression": expr, "returnByValue": True,
                       "awaitPromise": await_promise},
                      session_id=session_id)
        # self.send 已经剥掉了外层 {"id":..,"result":{...}}，
        # 所以 r 就是 CDP 的 result 对象：
        #   {"result": {"type": ..., "value": ...}, "exceptionDetails": {...}}
        if isinstance(r, dict) and "exceptionDetails" in r:
            return {"__error__": str(r["exceptionDetails"])[:300]}
        inner = r.get("result", {}) if isinstance(r, dict) else {}
        if not isinstance(inner, dict):
            return inner
        if "value" in inner:
            return inner["value"]
        if inner.get("type") == "undefined":
            return None
        if "description" in inner:
            return inner["description"]
        return str(inner) if inner else None

    def screenshot(self, session_id, name="shot.png", full=False):
        params = {"format": "png"}
        if full:
            params["captureBeyondViewport"] = True
        r = self.send("Page.captureScreenshot", params, session_id=session_id)
        os.makedirs(OUTDIR, exist_ok=True)
        path = os.path.join(OUTDIR, safe_output_name(name))
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))
        return path

    def close_tab(self, target_id):
        return self.send("Target.closeTarget", {"targetId": target_id})

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def wait_for_text(cdp, sid, needle, timeout=20, interval=0.8):
    """轮询页面直到 needle 出现在 body 文本里"""
    js = ("(()=>{const t=document.body?document.body.innerText:'';"
          f"return t.includes({json.dumps(needle)});}})()")
    end = time.time() + timeout
    while time.time() < end:
        try:
            if cdp.evaluate(js, sid):
                return True
        except Exception:
            pass                           # 页面跳转中 evaluate 可能瞬时失败
        time.sleep(interval)
    return False


def wait_ready(cdp, sid, timeout=15):
    """等 document.readyState 到位"""
    end = time.time() + timeout
    while time.time() < end:
        st = cdp.evaluate("document.readyState", sid)
        if st in ("interactive", "complete"):
            return st
        time.sleep(0.5)
    return cdp.evaluate("document.readyState", sid)
