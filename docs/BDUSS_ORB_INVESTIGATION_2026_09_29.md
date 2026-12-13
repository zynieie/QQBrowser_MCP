# 百度网盘 BDUSS 攻坚 + QQ 浏览器 ORB 拦截调查日志

> **日期**: 2026-09-29（实测） / 2026-11-28（从 SKILL.md 原 §13/§14 全文归档；正文已压缩为 SKILL §7）
> **状态**: ⛔ 此路不通（ORB 网络层拦截），仅 QQ 浏览器 CDP 可行但被拦
> **关联**: SKILL.md §7（压缩版结论）· `src/pan_login_helper.py`（登录态探测脚本）

---

## 1. 问题与逐条排除（原 SKILL §13 全文）

**问题**: 要往网盘里转存分享资源,必须有网页端 `BDUSS` Cookie。

**逐条排除的结果**:

| 尝试的路 | 结果 |
|----------|------|
| 本机 Chrome | ❌ 没有百度网盘登录态 |
| 本机 Edge | ❌ Cookie 是 `v20`(App-Bound Encryption),普通 DPAPI 解不开 |
| 115Chrome | ❌ 有百度 cookie 但无 BDUSS |
| Quark | ❌ 有百度 cookie 但无 BDUSS |
| 百度网盘**客户端** Electron profile | ❌ **根本没有 Chromium profile** —— 全盘扫描 `%APPDATA%\Baidu` 与 `%LOCALAPPDATA%\Baidu` 下 **0 个** `Cookies` / `Local State` / `*.ldb` 文件。客户端的登录态存在自研的加密 `PersonalSetting.xml` / `XepConfig.dat` 里,不是标准 Chromium 加密 |
| Windows 凭据管理器 | ❌ 标准用户令牌下 `CredEnumerateW` 触发 access violation |
| **QQ 浏览器 CDP** | ⏳ **唯一可行路径**,待扫码登录 |

**关键判据**: 只要某个浏览器 `.pan.baidu.com` 下没有 `BDUSS`,
就说明那个浏览器根本没登过百度网盘,**再怎么折腾加密格式也没用**。

**实测背景（2026-09-29 MCP server 首跑）**:

```
CDP 可达: Chrome/138.0.7204.0
tab 数: 8
全量 335 条 cookie, 92 个域名
.pan.baidu.com: 18 条 → 但无 BDUSS
```

`BDUSS` 是百度网盘网页端登录态的**唯一硬凭据**,开放平台 `access_token` 无法顶替。
拿不到它就只能只读,不能建目录/转存。

**下一步**: ⚠️ **已确认此路不通**（见下节 ORB 拦截）。

---

## 2. QQ 浏览器 ORB 拦截百度登录页（原 SKILL §14 全文）

### 现象

对 `https://pan.baidu.com/disk/main` 抓 `Network.*` 事件，得到：

```
响应总数: 398   4xx/5xx: 2
失败传输: 93  →  全部 net::ERR_BLOCKED_BY_ORB
passport 命中 0    vcode 命中 0    sapi 命中 0    wappass 命中 0
```

页面 DOM 结果:

```json
{"len": 1314, "iframes": [], "canvases": 0, "inputs": 0, "pwd": false}
```

**整页连一个 `<input>` 都没有** —— 百度 pass SDK 登录组件根本没被加载。
反复 `Page.reload` / `Page.navigate` 均无效，`localStorage.passLoginType=qrcode`
已经在页面脚本里设好了，但组件就是起不来。

### 根因

`ERR_BLOCKED_BY_ORB` = **Opaque Response Blocking**。QQ 浏览器 21.7（Chromium 138）
对「非导航、跨域、CORS 响应缺少正确头」的资源一律拒绝。
百度 pass SDK 的 chunk 恰好命中这条规则。

> ⚠️ **这不是 CDP 用法问题，也不是选择器/时序问题。** 换 Playwright、
> 换 `Page.reload`、`ignoreCache`、点"去登录"按钮都无效 ——
> 被拦的是**网络层**，JS 压根收不到代码。

### 顺带排除的其它路

| 尝试 | 结果 |
|---|---|
| `passport.baidu.com/v2/api/qrcode` | HTTP 200 但**只回 362 字节占位 PNG**，非有效二维码 |
| `passport.baidu.com/v2/api/qrlogin` | **HTTP 404**（`nginx/1.9.1`）|
| `passport.baidu.com/v2/?tpl=netdisk` | **HTTP 404** —— `/v2/` 整条路径已废弃 |
| `cgi-bin/genimage` | HTTP 400 |
| 从 `login.c8830c27.js` 找接口 | 该文件仅 3.7 KB 是壳，真逻辑在 `chunk-common` / `chunk-vendors` |
| `chunk-common` 里的 pass SDK | ✅ 入口确认：`passport.baidu.com/passApi/js/wrapper.js`（**HTTP 200**，7 KB 引导壳，运行时动态加载模块）|

**新架构（2026 起）**：`passport.baidu.com/v2/` 已下线 → 改用
`passport.baidu.com/passApi/js/wrapper.js` + `uni_login_wrapper.js`，
网盘页通过 `window.passport.use("login", {loginVersion:"v4"/"v5"})` 挂载。
SDK 是**运行时动态拼装**的，静态正则扒不出接口，必须真实执行。

### 正确解法（按推荐顺序）

1. **换浏览器**：Edge / Chrome 打开 `https://pan.baidu.com/disk/main` 手动扫码，
   登录后从它的 Cookies 库取 `BDUSS`。
   ⚠️ 但 Edge 用 `v20`(App-Bound Encryption)，普通 DPAPI 解不开 →
   需让 Edge 也以 `--remote-debugging-port` 启动，再走本 MCP 的 `Storage.getCookies`。
2. **手机端授权**：百度网盘 App 登录后，用「扫一扫」把网页版登录，
   或走「开发者/设备管理」路径。成本最低但依赖手工。
3. **pass SDK 逆向**：执行 `wrapper.js` 并 hook `XHR/fetch`，
   记录它真正发出的二维码与轮询请求，再脱离浏览器复现。
   成本最高，但唯一能全自动的路。

### ⭐ 沉淀的经验

> **浏览器内出现 `ERR_BLOCKED_BY_ORB` 大量失败时，不要再调 JS / 选择器 / 时序 ——
> 直接换浏览器内核或走 HTTP 协议层。** 浪费时间的典型症状是：
> 「页面能导航成功、标题正确、但目标组件永远是空的」。
