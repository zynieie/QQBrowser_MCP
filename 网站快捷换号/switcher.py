# -*- coding: utf-8 -*-
"""switcher.py — cookie 快照/切换的纯逻辑（不碰浏览器，便于单元测试）。

核心概念
--------
* **scope（作用域）**：一组站点根域，例如 `["bilibili.com"]`。
  cookie 的 domain 去掉前导点后，等于根域或以 `.根域` 结尾即算命中。
* **identity（身份键）**：`(name, domain, path[, partitionKey])`。
  CDP 里同名 cookie 可以有多个 domain/path，删除/覆盖必须按三元组定位。
* **plan（切换计划）**：
    - `set`    ：要写入的快照 cookie
    - `expire` ：当前浏览器里有、但快照里没有的同作用域 cookie → 用"过期覆盖"删除
  **只动 scope 内、且不在快照里的 cookie**，其余登录态一律不碰。

安全
----
* 任何对外文本（describe/summarize）**只输出 name/domain/path/长度**，永不输出 value。
* 不使用 `Storage.clearCookies` / `clearDataForOrigin`（会误删整个上下文/源的 cookie）。
"""

# getCookies 返回、且 setCookies 接受的字段（CookieParam）
PARAM_FIELDS = (
    "name", "value", "domain", "path", "secure", "httpOnly", "sameSite",
    "expires", "priority", "sameParty", "sourceScheme", "sourcePort",
    "partitionKey",
)


def norm_domain(d: str) -> str:
    """`.example.com` → `example.com`；统一小写。"""
    return (d or "").lstrip(".").lower()


def in_scope(cookie_domain: str, roots) -> bool:
    """cookie 的 domain 是否落在任一根域的作用域内。"""
    cd = norm_domain(cookie_domain)
    for r in roots:
        rn = norm_domain(r)
        if not rn:
            continue
        if cd == rn or cd.endswith("." + rn):
            return True
    return False


def cookie_key(c: dict):
    """身份键：name + domain + path + partitionKey（若有）。"""
    pk = c.get("partitionKey")
    return (c.get("name"), norm_domain(c.get("domain", "")),
            c.get("path", "/"), json_key(pk) if pk else None)


def json_key(obj):
    """把 partitionKey 之类的小结构转成可哈希的稳定表示。"""
    if isinstance(obj, dict):
        return tuple(sorted((k, json_key(v)) for k, v in obj.items()))
    if isinstance(obj, list):
        return tuple(json_key(v) for v in obj)
    return obj


def to_param(c: dict) -> dict:
    """getCookies 的 Cookie → setCookies 的 CookieParam。

    * session cookie（expires == -1 / session=True）**不能**带 expires，否则被拒。
    * 只保留 PARAM_FIELDS，且丢弃 None，避免 CDP 报参数错误。
    """
    out = {}
    for k in PARAM_FIELDS:
        if k in c and c[k] is not None:
            out[k] = c[k]
    is_session = c.get("session") or c.get("expires", -1) in (-1, 0, None)
    if is_session:
        out.pop("expires", None)
    out.setdefault("path", "/")
    return out


def expire_param(c: dict) -> dict:
    """把一个现存 cookie 变成"过期覆盖"参数（等效删除，且只影响这一条）。"""
    p = to_param(c)
    p["value"] = ""
    p["expires"] = 1          # 1970-01-01 UTC + 1s
    return p


def describe(c: dict) -> str:
    """人读描述 —— 不含 value。"""
    return (f"{c.get('name')}@{norm_domain(c.get('domain',''))}"
            f"{c.get('path','/')} len={len(c.get('value') or '')}"
            f"{' httpOnly' if c.get('httpOnly') else ''}")


def build_plan(current, snapshot_cookies, roots) -> dict:
    """返回 {'set': [...], 'expire': [...], 'stats': {...}}。

    current / snapshot_cookies 都是 getCookies 风格的 cookie 列表。
    """
    snap_keys = {cookie_key(c) for c in snapshot_cookies}
    in_scope_now = [c for c in current if in_scope(c.get("domain", ""), roots)]
    expire = [c for c in in_scope_now if cookie_key(c) not in snap_keys]
    return {
        "set": [to_param(c) for c in snapshot_cookies],
        "expire": [expire_param(c) for c in expire],
        "stats": {
            "scope_now": len(in_scope_now),
            "snapshot": len(snapshot_cookies),
            "to_set": len(snapshot_cookies),
            "to_expire": len(expire),
            "untouched": len(current) - len(in_scope_now),
        },
    }


def diff_names(current, snapshot_cookies, roots) -> dict:
    """verify 用：只比较身份键，返回缺失/多余的名字（不含 value）。"""
    cur = {cookie_key(c): c for c in current if in_scope(c.get("domain", ""), roots)}
    snap = {cookie_key(c): c for c in snapshot_cookies}
    missing = [describe(snap[k]) for k in snap if k not in cur]
    extra = [describe(cur[k]) for k in cur if k not in snap]
    return {"missing": missing, "extra": extra,
            "matched": len(set(cur) & set(snap))}


def apply_plan(cdp, plan: dict) -> dict:
    """把计划写进浏览器（browser-level `Storage.setCookies`）。

    先写后删：避免"先删后写"中间态导致站点判定已登出。
    """
    written = 0
    if plan["set"]:
        cdp.send("Storage.setCookies", {"cookies": plan["set"]})
        written = len(plan["set"])
    expired = 0
    if plan["expire"]:
        cdp.send("Storage.setCookies", {"cookies": plan["expire"]})
        expired = len(plan["expire"])
    return {"written": written, "expired": expired}


def matching_pages(cdp, roots):
    """找出 URL 命中作用域的 page tab（供 --reload 用）。"""
    hits = []
    for p in cdp.pages():
        url = p.get("url", "")
        if url.startswith(("http://", "https://")):
            host = url.split("/", 3)[2].split(":")[0].lower()
            if in_scope(host, roots):
                hits.append(p)
    return hits


def reload_pages(cdp, pages):
    """对指定 tab 发 Page.reload（不动 URL、不关 tab）。"""
    n = 0
    for p in pages:
        try:
            sid = cdp.attach(p["id"])
            try:
                cdp.send("Page.reload", {"ignoreCache": False}, session_id=sid)
                n += 1
            finally:
                try:
                    cdp.detach(sid)
                except Exception:
                    pass
        except Exception:
            continue
    return n


def summarize(plan: dict, limit: int = 12) -> list:
    """把计划转成人读文本行（无 value）。"""
    s = plan["stats"]
    lines = [
        f"作用域内现有 cookie: {s['scope_now']}   快照: {s['snapshot']}",
        f"将写入: {s['to_set']}   将过期删除: {s['to_expire']}   "
        f"完全不碰: {s['untouched']}",
    ]
    for title, key in (("写入", "set"), ("过期删除", "expire")):
        items = plan[key]
        if not items:
            continue
        lines.append(f"  [{title}] 共 {len(items)} 条:")
        for c in items[:limit]:
            lines.append(f"    - {describe(c)}")
        if len(items) > limit:
            lines.append(f"    … 另有 {len(items) - limit} 条（--verbose 全列）")
    return lines


__all__ = [
    "norm_domain", "in_scope", "cookie_key", "to_param", "expire_param",
    "describe", "build_plan", "diff_names", "apply_plan",
    "matching_pages", "reload_pages", "summarize",
]
