# -*- coding: utf-8 -*-
"""
demo_read_cookie.py — 补上 SKILL.md 的 V-G01 缺口

用 CDP 从**已接管的真身 QQ 浏览器**读 cookie（`Network.getAllCookies`）
+ 用 `document.cookie` 读页面可见 cookie（覆盖 httpOnly 之外的）。

这比去磁盘上解 `Cookies` SQLite 强在哪：
  · 不需要 DPAPI / AES-GCM，绕开 Edge 的 v20 App-Bound 加密
  · 拿到的是**运行中**的真实 cookie，不是历史快照
  · 登录态刚刷新过就能立刻读到

用法：
    python demo_read_cookie.py                      # 概览：多少 cookie / 多少域名
    python demo_read_cookie.py --host baidu         # 只看某域名的 cookie 名
    python demo_read_cookie.py --dump BDUSS        # 导出指定 cookie 的值
    python demo_read_cookie.py --find-pan          # 找百度网盘登录态
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_utils import CDP, OUTDIR, setup_console  # noqa: E402


def all_cookies(cdp):
    """browser-level 拿全量 cookie（需要任一 page session 已 enable Network）"""
    r = cdp.send("Storage.getCookies")
    return r.get("cookies", [])


def page_cookies(cdp, host_filter):
    """开一个 tab 访问目标站，用 document.cookie 读（只覆盖非 httpOnly）"""
    results = []
    for t in cdp.pages():
        url = t.get("url", "")
        if host_filter and host_filter not in url:
            continue
        try:
            sid = cdp.attach(t["id"])
            val = cdp.evaluate("document.cookie", sid)
            if val:
                results.append({"url": url, "title": t.get("title"),
                                "cookie_str": val})
            cdp.send("Target.detachFromTarget",
                     {"sessionId": sid})
        except Exception as e:
            results.append({"url": url, "error": str(e)[:120]})
    return results


def main():
    setup_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", help="只看含该子串的域名")
    ap.add_argument("--dump", help="导出指定 name 的 cookie 值")
    ap.add_argument("--find-pan", action="store_true",
                    help="专门找百度网盘登录态 (BDUSS/STOKEN/PTOKEN)")
    ap.add_argument("--save", help="把结果存到这个 json")
    args = ap.parse_args()

    cdp = CDP()
    try:
        print("=" * 72)
        print(f"QQ 浏览器 CDP 已接管，当前 tab 数: {len(cdp.targets())}")
        print("=" * 72)

        # 需要一个 page session 才能用 Storage.getCookies
        pages = cdp.pages()
        if not pages:
            print("没有可用的 page tab")
            return
        sid = cdp.attach(pages[0]["id"])
        cdp.send("Network.enable", session_id=sid)

        cks = all_cookies(cdp)
        hosts = {}
        for c in cks:
            hosts.setdefault(c.get("domain", "?"), []).append(c.get("name"))

        print(f"\n全量 cookie: {len(cks)} 条，覆盖 {len(hosts)} 个域名")

        if args.find_pan:
            print("\n=== 百度网盘登录态搜索 ===")
            keys = ("BDUSS", "STOKEN", "PTOKEN", "PANAGRAPH", "BAIDUID",
                    "BAIDUID_BFESS", "BIDUPSID")
            hit = [c for c in cks
                   if "baidu" in c.get("domain", "")
                   and c.get("name") in keys]
            if not hit:
                print("  未找到任何百度 cookie —— 该浏览器没登过百度网盘")
            for c in hit:
                v = c.get("value", "")
                print(f"  {c['domain']:<24} {c['name']:<16} "
                      f"len={len(v)}  httpOnly={c.get('httpOnly')}")
            if args.dump and hit:
                name = args.dump
                for c in hit:
                    if c["name"] == name:
                        print(f"\n{name} = {c['value']}")
            out = os.path.join(OUTDIR, "cookie_baidu.json")
            os.makedirs(OUTDIR, exist_ok=True)
            json.dump(hit, open(out, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=2)
            print(f"\n已保存 -> {out}")
            return

        if args.host:
            sub = args.host
            matched = {d: ns for d, ns in hosts.items() if sub in d}
            print(f"\n域名含 '{sub}' 的: {len(matched)}")
            for d, ns in sorted(matched.items()):
                print(f"  {d:<36} {len(ns)} 个: {', '.join(ns[:12])}")
            if args.dump:
                for c in cks:
                    if args.dump in c.get("name", "") and \
                            (not args.host or args.host in c.get("domain", "")):
                        print(f"\n{c['name']} = {c['value']}")
            return

        print("\n全部域名:")
        for d, ns in sorted(hosts.items(), key=lambda x: -len(x[1]))[:40]:
            print(f"  {d:<40} {len(ns)}")

        if args.save:
            outdir = os.path.abspath(OUTDIR)
            target = os.path.abspath(args.save)
            try:
                inside = os.path.commonpath([outdir, target]) == outdir
            except ValueError:          # Windows 跨盘符
                inside = False
            if not inside:
                print(f"[拒绝] --save 只能写到 {OUTDIR} 内")
                return
            os.makedirs(os.path.dirname(target) or outdir, exist_ok=True)
            with open(target, "w", encoding="utf-8") as f:
                json.dump(cks, f, ensure_ascii=False, indent=2)
            print(f"\n全量已保存 -> {target}  （敏感，勿外传）")
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
