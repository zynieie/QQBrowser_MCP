# -*- coding: utf-8 -*-
"""
QQBrowser MCP Server — 把 CDP 能力包成标准 MCP 协议

启动：
    python mcp_server.py            # stdio 传输（给 MCP 客户端）
    python mcp_server.py --check    # 自检：只探不连

前置：QQBrowser 必须以 --remote-debugging-port=9222 启动。
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "src"))
from cdp_utils import CDP, setup_console, wait_ready, wait_for_text  # noqa: E402

# ---------- MCP 协议实现（零依赖，JSON-RPC over stdio） ----------
PROTOCOL_VERSION = "2024-11-05"


def send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


class Server:
    def __init__(self):
        # 懒连接：浏览器没开时 server 仍能启动，首次工具调用才连 CDP
        self._c = None

    def _conn(self):
        if self._c is None:
            try:
                self._c = CDP()
            except Exception as e:
                raise RuntimeError(
                    "无法连接 CDP（http://localhost:9222）：浏览器未启动，或未带 "
                    "--remote-debugging-port=9222 启动。请让机主重启浏览器并带上端口。"
                    f"（原始错误：{type(e).__name__}: {e}）") from e
        return self._c

    # --- 工具实现 ---
    def list_tabs(self, pattern=""):
        ts = self._conn().targets()
        out = [{"id": t["id"], "type": t.get("type"),
                "title": t.get("title"), "url": t.get("url")}
               for t in ts if t.get("type") == "page"]
        if pattern:
            out = [t for t in out if pattern in (t["url"] or "")
                   or pattern in (t["title"] or "")]
        return {"count": len(out), "tabs": out}

    def open_tab(self, url, wait=3, screenshot="", keep=True):
        c = self._conn()
        tid, sid = c.new_tab("about:blank")
        try:
            c.send("Page.navigate", {"url": url}, session_id=sid)
            time.sleep(wait)
            wait_ready(c, sid, timeout=20)
            res = {"targetId": tid, "url": url,
                   "title": c.evaluate("document.title", sid)}
            if screenshot:
                res["screenshot"] = c.screenshot(sid, screenshot)
            return res
        finally:
            if not keep:
                try:
                    c.close_tab(tid)
                except Exception:
                    pass

    def eval_js(self, expr, tab_id="", wait=0, await_promise=False):
        c = self._conn()
        if tab_id:
            sid = c.attach(tab_id)
        else:
            pages = c.pages()
            if not pages:
                raise RuntimeError("没有可用的 page tab")
            sid = c.attach(pages[0]["id"])
        try:
            if wait:
                time.sleep(wait)
            return {"value": c.evaluate(expr, sid,
                                        await_promise=await_promise)}
        finally:
            try:
                c.detach(sid)
            except Exception:
                pass

    def read_cookies(self, domain_filter=""):
        # Storage.getCookies 是 browser-level 命令，无需 attach 任何 page
        cks = self._conn().send("Storage.getCookies").get("cookies", [])
        if domain_filter:
            cks = [c for c in cks if domain_filter in c.get("domain", "")]
        return {"count": len(cks),
                "cookies": [{"domain": c.get("domain"),
                             "name": c.get("name"),
                             "len": len(c.get("value", "")),
                             "httpOnly": c.get("httpOnly")}
                            for c in cks]}

    def get_cookie(self, name, domain_filter=""):
        cks = self._conn().send("Storage.getCookies").get("cookies", [])
        hit = [c for c in cks if c.get("name") == name
               and (not domain_filter or domain_filter in c.get("domain", ""))]
        return {"found": bool(hit),
                "value": hit[0].get("value") if hit else None,
                "domain": hit[0].get("domain") if hit else None}

    def set_cookie(self, name, value, domain, path="/"):
        c = self._conn()
        pages = c.pages()
        if not pages:
            raise RuntimeError("没有可用的 page tab")
        sid = c.attach(pages[0]["id"])
        try:
            r = c.send("Network.setCookie",
                       {"name": name, "value": value,
                        "domain": domain, "path": path},
                       session_id=sid)
        finally:
            try:
                c.detach(sid)
            except Exception:
                pass
        return {"ok": r.get("success", False)}

    def screenshot(self, tab_id="", name="mcp_shot.png", full=False):
        c = self._conn()
        if not tab_id:
            pages = c.pages()
            if not pages:
                raise RuntimeError("没有可用的 page tab")
            tab_id = pages[0]["id"]
        sid = c.attach(tab_id)
        try:
            return {"path": c.screenshot(sid, name, full)}
        finally:
            try:
                c.detach(sid)
            except Exception:
                pass

    def close_tab(self, tab_id):
        return {"closed": self._conn().close_tab(tab_id)}

    def wait_text(self, needle, tab_id="", timeout=20):
        c = self._conn()
        if not tab_id:
            pages = c.pages()
            if not pages:
                raise RuntimeError("没有可用的 page tab")
            tab_id = pages[0]["id"]
        sid = c.attach(tab_id)
        try:
            return {"found": wait_for_text(c, sid, needle, timeout)}
        finally:
            try:
                c.detach(sid)
            except Exception:
                pass

    # --- 分发 ---
    TOOLS = {
        "list_tabs": (list_tabs, {
            "type": "object",
            "properties": {"pattern": {"type": "string", "default": ""}},
            "description": "列出浏览器当前所有页面 tab"}),
        "open_tab": (open_tab, {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "wait": {"type": "integer", "default": 3},
                "screenshot": {"type": "string", "default": ""},
                "keep": {"type": "boolean", "default": True}},
            "required": ["url"],
            "description": "新开一个 tab 并跳转 URL；keep=false 时用完自动关闭"}),
        "eval_js": (eval_js, {
            "type": "object",
            "properties": {
                "expr": {"type": "string"},
                "tab_id": {"type": "string", "default": ""},
                "wait": {"type": "integer", "default": 0},
                "await_promise": {"type": "boolean", "default": False}},
            "required": ["expr"],
            "description": "在 tab 里执行 JS 并返回结果"}),
        "read_cookies": (read_cookies, {
            "type": "object",
            "properties": {"domain_filter": {"type": "string", "default": ""}},
            "description": "读取全量 cookie（只返回域名/名/长度，不返回明文）"}),
        "get_cookie": (get_cookie, {
            "type": "object",
            "properties": {"name": {"type": "string"},
                           "domain_filter": {"type": "string", "default": ""}},
            "required": ["name"],
            "description": "取单个 cookie 的明文值（敏感）"}),
        "set_cookie": (set_cookie, {
            "type": "object",
            "properties": {"name": {"type": "string"},
                           "value": {"type": "string"},
                           "domain": {"type": "string"},
                           "path": {"type": "string", "default": "/"}},
            "required": ["name", "value", "domain"],
            "description": "注入 cookie"}),
        "screenshot": (screenshot, {
            "type": "object",
            "properties": {"tab_id": {"type": "string", "default": ""},
                           "name": {"type": "string", "default": "mcp_shot.png"},
                           "full": {"type": "boolean", "default": False}},
            "description": "截图（name 只取文件名，存到项目 output/）"}),
        "close_tab": (close_tab, {
            "type": "object",
            "properties": {"tab_id": {"type": "string"}},
            "required": ["tab_id"],
            "description": "关闭 tab"}),
        "wait_text": (wait_text, {
            "type": "object",
            "properties": {"needle": {"type": "string"},
                           "tab_id": {"type": "string", "default": ""},
                           "timeout": {"type": "integer", "default": 20}},
            "required": ["needle"],
            "description": "轮询等待页面上出现某段文字"}),
    }

    def handle(self, req):
        method = req.get("method")
        rid = req.get("id")
        params = req.get("params", {})

        if method == "initialize":
            return {"protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "qqbrowser-mcp",
                                   "version": "1.0.0"}}
        if method == "tools/list":
            tools = []
            for n, (_, schema) in self.TOOLS.items():
                schema = dict(schema)
                desc = schema.pop("description", "")
                tools.append({"name": n, "description": desc,
                              "inputSchema": schema})
            return {"tools": tools}
        if method == "tools/call":
            name = params.get("name")
            args = params.get("arguments", {})
            if name not in self.TOOLS:
                return {"content": [{"type": "text",
                                     "text": f"未知工具 {name}"}],
                        "isError": True}
            try:
                fn, _ = self.TOOLS[name]
                res = fn(self, **args)
                return {"content": [{"type": "text",
                                     "text": json.dumps(res, ensure_ascii=False,
                                                        indent=2)}]}
            except Exception as e:
                return {"content": [{"type": "text",
                                     "text": f"{type(e).__name__}: {e}"}],
                        "isError": True}
        if method in ("notifications/initialized", "notifications/cancelled"):
            return None
        # 客户端健康检查与能力探测：即使没连浏览器也要能应答
        if method == "ping":
            return {}
        if method == "resources/list":
            return {"resources": []}
        if method == "prompts/list":
            return {"prompts": []}
        return {"error": {"code": -32601, "message": f"未知方法 {method}"}}

    def loop(self):
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except Exception:
                continue
            res = self.handle(req)
            if res is None or req.get("id") is None:
                continue
            msg = {"jsonrpc": "2.0", "id": req.get("id")}
            # JSON-RPC 错误必须是顶层 error；工具自身的失败是 result.isError
            if isinstance(res, dict) and "code" in res.get("error", {}):
                msg["error"] = res["error"]
            else:
                msg["result"] = res
            send(msg)


def main():
    setup_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="自检后退出")
    ap.add_argument("--tabs", action="store_true", help="打印 tab 列表后退出")
    args = ap.parse_args()

    if args.check:
        import urllib.request
        try:
            v = json.loads(urllib.request.urlopen(
                "http://localhost:9222/json/version", timeout=5).read())
            print("CDP 可达:", v.get("Browser"))
            print("WS     :", v.get("webSocketDebuggerUrl")[:60], "...")
            s = Server()
            print("tab 数 :", len(s._conn().pages()))
            print("工具   :", ", ".join(Server.TOOLS))
            s._c.close()
            print("\n自检通过，可以作为 MCP server 启动。")
        except Exception as e:
            print("自检失败:", type(e).__name__, e)
            print("请让机主以 --remote-debugging-port=9222 重启 QQBrowser"
                  "（AI 不得自行另起浏览器实例，见 AGENTS.md §9）")
            sys.exit(1)
        return

    if args.tabs:
        s = Server()
        print(json.dumps(s.list_tabs(), ensure_ascii=False, indent=2))
        s._c.close()
        return

    Server().loop()


if __name__ == "__main__":
    main()
