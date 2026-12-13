# -*- coding: utf-8 -*-
"""
pan_login_helper.py — 用 QQ 浏览器打开百度网盘，探测登录态并可完成登录

两件事：
  1. `check`  ：打开 pan.baidu.com，判定是否已登录（读 DOM 里的用户名/登录框）
  2. `sweep`  ：开一个 tab 访问网盘，把可见的登录态 cookie 抓出来

不代替用户输入密码 —— 登录这一步交给用户在已打开的窗口里做。
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_utils import CDP, OUTDIR, setup_console, wait_ready  # noqa: E402

PAN = "https://pan.baidu.com/disk/main"


def probe(cdp, keep=False):
    """开 tab 打开网盘首页，返回登录态判定"""
    tid, sid = cdp.new_tab("about:blank")
    cdp.send("Page.navigate", {"url": PAN}, session_id=sid)
    time.sleep(3)
    st = wait_ready(cdp, sid, timeout=20)
    time.sleep(3)                      # 等前端 SPA 渲染

    js = r"""
    (() => {
      const txt = document.body ? document.body.innerText : '';
      const t = txt.replace(/\s+/g, ' ').trim();
      // 常见登录态标志
      const logged = /退出|我的网盘|全部文件|最近|分享给我的/.test(t)
                    && !/扫码登录|手机号登录|立即登录/.test(t.slice(0, 400));
      const nameM = txt.match(/(?:退出|hi|Hi|你好)[^\n]{0,20}/);
      return JSON.stringify({
        title: document.title,
        url: location.href,
        head: t.slice(0, 400),
        logged_in: logged,
        has_qrcode: !!document.querySelector(
          '.qrcode, [class*="qrcode"], [class*="QRCode"], img[src*="qrcode"]'),
        has_pwd_box: !!document.querySelector(
          'input[type="password"], [class*="password"]'),
        cookie_len: document.cookie.length,
        cookie_names: document.cookie.split(';').map(s => s.split('=')[0].trim())
                           .filter(Boolean).slice(0, 40)
      });
    })()
    """
    raw = cdp.evaluate(js, sid)
    try:
        info = json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        info = {"raw": str(raw)[:500]}

    shot = cdp.screenshot(sid, "pan_login_state.png")

    print("=" * 72)
    print("百度网盘登录态探测")
    print("=" * 72)
    print("title     :", info.get("title"))
    print("url       :", info.get("url"))
    print("已登录    :", info.get("logged_in"))
    print("有二维码  :", info.get("has_qrcode"))
    print("有密码框  :", info.get("has_pwd_box"))
    print("cookie 数 :", info.get("cookie_len"))
    print("cookie 名 :", ", ".join(info.get("cookie_names") or []))
    print("页面文字  :", (info.get("head") or "")[:250])
    print("截图      :", shot)
    print("=" * 72)

    if not keep:
        cdp.close_tab(tid)
        print("（探测 tab 已关闭）")
    else:
        print(f"\n已保留 tab {tid}，请在该窗口完成登录后重跑 --keep 模式下的 sweep")
    return info, tid, sid


def sweep(cdp, tid, sid):
    """登录完成后，抓 cookie"""
    print("\n--- 抓取登录态 cookie ---")
    cdp.send("Network.enable", session_id=sid)
    r = cdp.send("Storage.getCookies")
    cks = r.get("cookies", [])
    baidu = [c for c in cks if "baidu" in c.get("domain", "")]
    print(f"全量 {len(cks)} 条，其中百度 {len(baidu)} 条")
    for c in baidu:
        v = c.get("value", "")
        print(f"  {c['domain']:<24} {c['name']:<16} len={len(v)}")

    keys = ("BDUSS", "STOKEN", "PTOKEN")
    hit = [c for c in baidu if c["name"] in keys]
    if hit:
        print("\n✅ 拿到网盘登录态：", [c["name"] for c in hit])
    else:
        print("\n⚠️ 仍无 BDUSS —— 说明这个浏览器还没登过百度网盘")

    out = os.path.join(OUTDIR, "pan_cookies.json")
    os.makedirs(OUTDIR, exist_ok=True)
    json.dump(baidu, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("已保存 ->", out, "（敏感，勿外传）")
    return hit


def main():
    setup_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="保留探测 tab 不关")
    ap.add_argument("--sweep", action="store_true",
                    help="登录后抓 cookie（配合 --keep）")
    ap.add_argument("--url", default=PAN)
    args = ap.parse_args()

    cdp = CDP()
    try:
        info, tid, sid = probe(cdp, keep=args.keep or args.sweep)
        if args.sweep:
            sweep(cdp, tid, sid)
    finally:
        cdp.close()


if __name__ == "__main__":
    main()
