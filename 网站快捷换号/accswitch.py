#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""accswitch.py — 网站快捷换号（cookie 会话快照 + 回灌）。

思路：把"当前浏览器里某个站点的登录态"存成加密快照；换号时把快照写回去，
省掉重新扫码/输密码/人机验证。只操作**你自己浏览器里已有的会话**。

用法（解释器用 python）:
  accswitch.py list
  accswitch.py snapshot <label> --domain bilibili.com [--domain ...] [--note ...]
  accswitch.py switch   <label> [--apply] [--no-backup] [--reload] [--verbose]
  accswitch.py verify   <label>
  accswitch.py remove   <label>

安全边界（对应 AGENTS.md §4/§5/§9）:
  · 只读真身浏览器（CDP 9222），不另起实例、不新建 profile
  · switch 默认 **dry-run**，必须显式 `--apply` 才写
  · 写之前自动把当前作用域 cookie 备份成 `_backup_<label>_<时间戳>`
  · 只动"作用域内且不在快照里"的 cookie，其余登录态一律不碰
  · 任何输出都不含 cookie 明文；存储用 DPAPI 加密
"""
import argparse
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PROJECT, "src"))
sys.path.insert(0, HERE)

from cdp_utils import CDP, setup_console  # noqa: E402
import switcher as S  # noqa: E402
import vault as V  # noqa: E402


def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def stamp() -> str:
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def read_cookies(cdp):
    return cdp.send("Storage.getCookies").get("cookies", [])


def cmd_list(args):
    labels = V.list_labels()
    if not labels:
        print("还没有任何快照。用 `snapshot <label> --domain <站点>` 创建。")
        return 0
    print(f"共 {len(labels)} 个快照（存储目录: {V.ACCOUNTS_DIR}）")
    for lb in labels:
        try:
            d = V.load(lb)
        except V.VaultError as e:
            print(f"  [损坏] {lb}: {e}")
            continue
        print(f"  - {lb}")
        print(f"      作用域: {', '.join(d.get('domains', []))}")
        print(f"      cookie: {d.get('cookie_count')} 条   "
              f"创建: {d.get('created_at')}"
              + (f"   备注: {d['note']}" if d.get("note") else ""))
    return 0


def cmd_snapshot(args):
    roots = [S.norm_domain(d) for d in args.domain]
    cdp = CDP()
    try:
        cks = read_cookies(cdp)
    finally:
        cdp.close()
    picked = [c for c in cks if S.in_scope(c.get("domain", ""), roots)]
    if not picked:
        print(f"[拒绝] 作用域 {roots} 下没有任何 cookie —— "
              f"确认站点写对了，且当前浏览器里已登录该站点。")
        return 1
    if len(picked) > 300 and not args.force:
        print(f"[拒绝] 命中 {len(picked)} 条 cookie，范围过大（可能 --domain 写太宽）。"
              f"确认无误请加 --force。")
        return 1
    payload = {
        "label": args.label,
        "domains": roots,
        "created_at": now(),
        "cookie_count": len(picked),
        "note": args.note or "",
        "cookies": picked,
    }
    path = V.save(args.label, payload)
    print(f"[OK] 已加密保存 {len(picked)} 条 cookie → {path}")
    print(f"     作用域: {', '.join(roots)}")
    print(f"     全浏览器共 {len(cks)} 条，其余登录态未读取、未保存。")
    for c in picked[:10]:
        print(f"       - {S.describe(c)}")
    if len(picked) > 10:
        print(f"       … 另有 {len(picked) - 10} 条")
    return 0


def cmd_switch(args):
    snap = V.load(args.label)
    roots = snap.get("domains", [])
    snap_cookies = snap.get("cookies", [])
    if not snap_cookies:
        print("[拒绝] 快照里没有 cookie。")
        return 1

    cdp = CDP()
    try:
        current = read_cookies(cdp)
        plan = S.build_plan(current, snap_cookies, roots)
        print(f"=== 切换到「{args.label}」 ===")
        print(f"作用域: {', '.join(roots)}")
        for line in S.summarize(plan, limit=200 if args.verbose else 12):
            print(line)

        if not args.apply:
            print("\n[dry-run] 未写入。确认无误后加 --apply 执行。")
            return 0

        if not args.no_backup:
            in_scope_now = [c for c in current
                            if S.in_scope(c.get("domain", ""), roots)]
            if in_scope_now:
                blabel = f"_backup_{V.safe_label(args.label)}_{stamp()}"
                V.save(blabel, {
                    "label": blabel,
                    "domains": roots,
                    "created_at": now(),
                    "cookie_count": len(in_scope_now),
                    "note": f"switch {args.label} 前的自动备份",
                    "cookies": in_scope_now,
                })
                print(f"\n[备份] 已保存切换前状态 → {blabel}（{len(in_scope_now)} 条）")

        res = S.apply_plan(cdp, plan)
        print(f"[写入] {res['written']} 条   [过期删除] {res['expired']} 条")

        if args.reload:
            pages = S.matching_pages(cdp, roots)
            n = S.reload_pages(cdp, pages)
            print(f"[刷新] 已 reload {n} 个同域 tab")
        else:
            print("[提示] 未刷新页面；如需立即生效可加 --reload")
        return 0
    finally:
        cdp.close()


def cmd_verify(args):
    snap = V.load(args.label)
    roots = snap.get("domains", [])
    cdp = CDP()
    try:
        current = read_cookies(cdp)
    finally:
        cdp.close()
    d = S.diff_names(current, snap.get("cookies", []), roots)
    print(f"=== 校验「{args.label}」 ===")
    print(f"作用域: {', '.join(roots)}")
    print(f"一致: {d['matched']}   缺失: {len(d['missing'])}   多余: {len(d['extra'])}")
    for title, key in (("缺失（快照有、现在没有）", "missing"),
                       ("多余（现在有、快照没有）", "extra")):
        for line in d[key][:20]:
            print(f"  [{title}] {line}")
        if len(d[key]) > 20:
            print(f"  [{title}] … 另有 {len(d[key]) - 20} 条")
    return 0


def cmd_remove(args):
    if V.remove(args.label):
        print(f"[OK] 已删除快照 {args.label}")
        return 0
    print(f"[跳过] 没有这个快照: {args.label}")
    return 1


def main():
    setup_console()
    ap = argparse.ArgumentParser(
        prog="accswitch.py", description="网站快捷换号（cookie 快照 + 回灌）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="列出所有加密快照").set_defaults(fn=cmd_list)

    p = sub.add_parser("snapshot", help="把当前浏览器里某站点的登录态存成快照")
    p.add_argument("label")
    p.add_argument("--domain", action="append", required=True,
                   help="站点根域，可重复；如 --domain bilibili.com")
    p.add_argument("--note", default="")
    p.add_argument("--force", action="store_true", help="超过 300 条也照存")
    p.set_defaults(fn=cmd_snapshot)

    p = sub.add_parser("switch", help="把快照写回浏览器（默认 dry-run）")
    p.add_argument("label")
    p.add_argument("--apply", action="store_true", help="真正写入")
    p.add_argument("--no-backup", action="store_true", help="跳过切换前自动备份")
    p.add_argument("--reload", action="store_true", help="写完 reload 同域 tab")
    p.add_argument("--verbose", action="store_true", help="列出全部 cookie")
    p.set_defaults(fn=cmd_switch)

    p = sub.add_parser("verify", help="对比当前浏览器与快照（只看名字，不看值）")
    p.add_argument("label")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("remove", help="删除快照")
    p.add_argument("label")
    p.set_defaults(fn=cmd_remove)

    args = ap.parse_args()
    try:
        return args.fn(args)
    except V.VaultError as e:
        print(f"[存储错误] {e}")
        return 1
    except Exception as e:
        print(f"[错误] {type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
