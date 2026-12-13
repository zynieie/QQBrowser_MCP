# Browser MCP vs 普通 MCP：深度对比

> **一句话总结**：普通 MCP 是"AI 的虚拟机浏览器"，Browser MCP 是"AI 借尸还魂到用户真身浏览器"。

> ⚠️ **历史文档（写于 2026-08，早于 `mcp_server.py` 存在）**：
> 2026-12-05 已按事实校正其中的**路径**与**工具名**；带日期的实测数字（cookie 条数、
> 截图大小、进程数）保留为**当时实测值**，当前事实以 `README.md` / `SKILL.md` 为准。
> 2026-12-05 晚追加 **§九**：本文档的 CDP 能力第一次被**项目外工具**（`bilibili_subtitle_tool`）
> 当作依赖使用，附实测案例与对该工具旧结论的更正。

---

## 一、什么是 MCP（Model Context Protocol）

MCP 是 Anthropic 推出的**标准协议**，让 AI 客户端（Claude Code / Cursor 等）能调用外部工具。每个 MCP server 提供一组 `tool` 函数。

### 普通 MCP 的浏览器能力（典型实现）

| MCP server | 给 AI 什么 | 隔离性 |
|------------|-----------|--------|
| Playwright MCP | 一个无头 Chromium 进程 + Playwright API | **完全隔离** |
| BrightData MCP | 远程代理浏览器 + 代理 IP | 完全隔离 |
| Jina Reader MCP | 服务端 HTML→Markdown 转换 | 完全隔离 |
| 自己实现的 MCP | 自己启动浏览器 + 自己维护 cookie | 完全隔离 |

**共同特征**：
- AI 用的浏览器**独立于用户本人的浏览器**
- AI 的 cookie / 登录态 / User-Agent **与用户隔离**
- MCP server 通常跑在**远程或本地容器**，与用户真实身份无交集

---

## 二、Browser MCP（本项目）做了什么

通过 Chrome DevTools Protocol 的 `--remote-debugging-port=9222`，**直接 attach 到用户本机的 QQ 浏览器**。

### 关键差异

```
普通 MCP:  AI ←→ MCP server ←→ AI 自启的 Chromium（隔离）
Browser MCP:  AI ←→ CDP ←→ 用户本人的 QQ 浏览器（接管）
```

### 接管实测（2026-08-17）

```
QQBrowser 进程:  35 个，全部启动带 --remote-debugging-port=9222
CDP 端口 9222:  监听中（PID 30328）
Cookie 总数:    3115 条，覆盖 975+ 个域名   ← 2026-08-17 实测；
                                              2026-11-27 复核为 444 条 / 123 域名（随浏览器状态变化）

接管动作:
  Target.createTarget → 新开 tab
  Page.navigate       → 跳到 https://minimaxi.com
  Page.captureScreenshot → 截图 481KB PNG
  Target.closeTarget  → 清理 tab

截图证据: QQBrowser_MCP\output\minimax_open_proof.png
  → MiniMax H3 主页在用户的 QQ 浏览器里真实渲染（当前文件 810,695 B）
```

---

## 三、维度对比

### 3.1 身份真实性

| 场景 | 普通 MCP | Browser MCP |
|------|----------|-------------|
| 打开 B 站 | 看到的是**游客/未登录态** | 看到的是**用户本人主页**，已登录账号 |
| 打开淘宝 | 看购物车=空 | 看购物车=用户收藏的商品 |
| 打开 YouTube | 推荐=算法冷启 | 推荐=用户历史兴趣 |
| 打开 Pixiv | 看 pixiv 主页 | 看用户的**关注/收藏** |

**原因**：Browser MCP 用的就是用户已登录的浏览器，cookie 真实有效。

### 3.2 登录成本

| 场景 | 普通 MCP | Browser MCP |
|------|----------|-------------|
| AI 要访问一个用户已登录的网站 | ❌ 重新登录一次 | ✅ 直接用 |
| AI 要访问一个新网站 | 重新登录 | 用户登录一次，AI 永久可用 |
| 用户手机扫码的网站 | MCP 完全没办法 | 用户扫码 → AI 直接用 |

**量化**：用户 975 个已登录域名 → 普通 MCP 要重登 975 次，Browser MCP **零次**。

### 3.3 持久性

| 维度 | 普通 MCP | Browser MCP |
|------|----------|-------------|
| Cookie 寿命 | MCP 进程退出即丢 | QQ 浏览器长期运行，**自动续期** |
| 登录态失效 | MCP 不知道 | QQ 浏览器自动续期 |
| 跨会话 | 每次重新来 | 用户登一次，AI 永久用 |

### 3.4 自动化能力

| 能力 | 普通 MCP | Browser MCP |
|------|----------|-------------|
| 点击 / 填表 | ✅ Playwright | ✅ Playwright（**但有版本兼容问题**） |
| 截图 | ✅ | ✅ |
| 跳转 URL | ✅ | ✅ |
| 读 localStorage | ✅ | ✅ |
| **读用户的订阅/余额/会员状态** | ❌ 隔离 | ✅ 直接继承 |
| **以用户身份发帖/评论/下单** | ❌ | ✅ |
| 修改用户偏好 | 只能改 MCP 自己的 | ✅ 直接改用户浏览器 |

### 3.5 安全模型

| 风险 | 普通 MCP | Browser MCP |
|------|----------|-------------|
| AI 行为影响用户账号 | ❌ 隔离，不影响 | ⚠️ **AI = 用户本人** |
| 误操作后果 | 仅污染沙盒 | **可能影响真实账号** |
| 需要用户授权 | MCP 配置授权 | **debug port 本身就是授权** |

**注意**：Browser MCP 把安全门槛从"AI 操作沙盒"提升到"AI 等同用户"——这是双刃剑。

---

## 四、架构差异

### 4.1 普通 MCP 架构

```
┌────────────────────────────────────────┐
│  MCP Server (本地或远程)                │
│  ┌──────────────────────────────────┐  │
│  │ 自启动 Chromium 进程              │  │
│  │   ├─ 自己的 cookie jar            │  │
│  │   ├─ 自己的 profile               │  │
│  │   └─ 自己的 User-Agent            │  │
│  └──────────────────────────────────┘  │
│  暴露 tool: navigate / screenshot / ...│
└────────────────────────────────────────┘
        ↑ JSON-RPC over stdio/SSE
┌────────────────────────────────────────┐
│  AI 客户端 (Claude Code)                │
└────────────────────────────────────────┘
```

### 4.2 Browser MCP 架构（本项目）

```
┌────────────────────────────────────────┐
│  AI 客户端 (Python 脚本)                │
│    ↓ websocket-client                  │
│  ws://localhost:9222/devtools/browser  │
└────────────────────────────────────────┘
        ↑ Chrome DevTools Protocol (CDP)
┌────────────────────────────────────────┐
│  用户本人的 QQ 浏览器 (已运行)           │
│  ┌──────────────────────────────────┐  │
│  │ 真实 profile: 用户                 │  │
│  │   ├─ 3115 条 cookie (975+ 域名)   │  │  ← 2026-08-17 实测值
│  │   ├─ 真实的登录态                  │  │
│  │   └─ 真实的历史 / 偏好            │  │
│  └──────────────────────────────────┘  │
└────────────────────────────────────────┘
```

---

## 五、关键技术点

### 5.1 启动 QQ 浏览器带 debug port

桌面快捷方式参数：
```
C:\Program Files\QQBrowser\QQBrowser.exe
  -sc=desktopshortcut -fixlaunch=0
  --remote-debugging-port=9222
  --remote-allow-origins=*
```

`--remote-allow-origins=*` 必须加，否则 Playwright 连接会被 403 拒绝。

### 5.2 纯 CDP 四件套

不需要 Playwright，websocket-client 直接发 4 个 CDP 命令就能完成"开 tab + 跳 URL + 截图 + 关 tab"：

```python
import websocket, json, base64

ws = websocket.create_connection('ws://localhost:9222/devtools/browser/...')

# 1. 新 tab
r = send(ws, 'Target.createTarget', {'url': 'about:blank'})
target_id = r['targetId']

# 2. attach
r = send(ws, 'Target.attachToTarget', {'targetId': target_id, 'flatten': True})
session_id = r['sessionId']

# 3. 跳转
send(ws, 'Page.navigate', {'url': 'https://minimaxi.com'}, session_id=session_id)

# 4. 截图
r = send(ws, 'Page.captureScreenshot', {'format': 'png'}, session_id=session_id)
with open('proof.png', 'wb') as f:
    f.write(base64.b64decode(r['data']))

# 5. 关 tab
send(ws, 'Target.closeTarget', {'targetId': target_id})
```

详见 `src/demo_open_minimax.py`。

### 5.3 Playwright 兼容性陷阱

Playwright 1.48 + QQ Browser (Chrome/138) **协议握手失败**：
```
playwright._impl._errors.TimeoutError: BrowserType.connect_over_cdp: Timeout 30000ms exceeded.
  <ws connecting> ws://localhost:9222/devtools/browser/...
  - <ws connected> ws://localhost:9222/devtools/browser/...
```

**WebSocket 连得上，但 CDP 协议不识别 QQ Browser 报告的 Chrome 版本**。解法：

1. ✅ **绕开**：用纯 CDP（已实测通过）
2. ⏳ **升级 Playwright** ≥1.50 看是否解决（pip 当前 latest 还是 1.48）
3. ⏳ **降级 QQ Browser** 到 chromium 130 时代的版本

---

## 六、未来路线：从 Python 工具到标准 MCP

> ✅ **本节已成历史**：`mcp_server.py` 已于 **2026-09-29** 落地（协议 `2024-11-05`）。
> 下面是当时的设想；**实际工具名与路径已按事实更正**，完整现状见 `README.md` "🔌 MCP Server"。

当前形态（2026-08 时）：Python 脚本直调 CDP（已是"超能力"，但还不是 MCP server）。

### 升级路径（当时的设想）

```
v0.1 (2026-08)  Python 脚本直调 CDP
              ↓ 包装 stdio JSON-RPC
v0.2          本地 MCP server，暴露工具（当时设想的命名）:
                - browser_navigate(url)
                - browser_screenshot(path)
                - browser_evaluate(js)
                - browser_cookies(domain)
                - browser_click(selector)
              ↓ 注册到客户端 mcp 配置
v1.0          客户端直接调工具
```

### 实际落地的注册配置（2026-12-05 更正）

```json
// 路径按实际客户端调整；注册后需在客户端启用/信任
{
  "mcpServers": {
    "qqbrowser": {
      "command": "python",
      "args": ["QQBrowser_MCP\\mcp_server.py"],
      "env": { "PYTHONIOENCODING": "utf-8" }
    }
  }
}
```

> ⚠️ 原文档此处写的 `<兄弟项目目录>\MCP\browser_mcp\src\mcp_server.py` **是错的**：
> 项目实际在 `QQBrowser_MCP\`，且 `mcp_server.py` 在**项目根目录**（不在 `src/`）。
> 实际工具名也不是 `browser_*`，而是 9 个：`list_tabs` / `open_tab` / `eval_js` /
> `read_cookies` / `get_cookie` / `set_cookie` / `screenshot` / `close_tab` / `wait_text`。

用户在客户端里直接说：
> "打开 minimax 官网截图给我"

客户端自动调用 `open_tab` + `screenshot`，无需用户手动跑脚本。

---

## 七、与其他 MCP 类项目的对比

| 项目 | 路径 | 隔离性 | 用途 |
|------|------|--------|------|
| `<兄弟项目目录>\claude-browser\` | Node Playwright 启新浏览器 | 隔离 | 通用浏览器自动化 |
| `<兄弟项目目录>\Nas_mcp\` | 绿联 NAS Selenium | 隔离 | NAS 后台管理 |
| `qq_browser_cookie\` | CDP 拿 cookie | 不打开新会话 | **纯 cookie 提取** |
| **`<兄弟项目目录>\browser_mcp\`** | **CDP 接管 QQ 浏览器** | **接管真实身份** | **真·掌控类** |

---

## 八、一句话结论

> **Browser MCP 不是"又一个 MCP server"，它是"绕过 MCP 沙盒的浏览器接管术"。**
> 当 AI 用上 Browser MCP，它就**不再是 AI，而是用户本人在上网**。

---

**作者**：维护者替用户整理
**日期**：2026-08-17
**证据**：`output/minimax_open_proof.png`（MiniMax H3 在用户 QQ 浏览器里真实渲染）

---

## 九、2026-12-05 复核：本文档的能力第一次被项目外工具依赖

> 场景：用户要用 `<兄弟项目目录>\bilibili_subtitle_tool` 拉 B 站字幕（BV1G6VV68EKG）。
> 那个工具自带的 Selenium / Playwright / requests+SESSDATA 三条路线**全部失败**，
> 最后是靠本项目 §二 的 CDP 能力做成的。完整路线写在
> `<兄弟项目目录>\bilibili_subtitle_tool\QQBROWSER_CDP路线.md`，这里只记和本项目相关的部分。

### 9.1 实际用了什么

```
cdp_utils.CDP  →  Target.createTarget（开自己的 tab）
               →  Target.attachToTarget(flatten)
               →  Page.navigate（加载视频页）
               →  Runtime.evaluate ×N（在页面里 fetch B 站接口，借真身登录态）
               →  Target.closeTarget（只关自己开的）
```

**没用** `Storage.getCookies`、没用 `Network.setCookie`、没读任何 cookie 明文。
登录态只通过页面内 `fetch('/x/web-interface/nav')` 验活，看 `isLogin` 布尔值。

### 9.2 为什么必须走真身（而不是工具自起的 undetected Chrome）

| 路线 | 结果 |
|---|---|
| 工具 requests + 缓存 SESSDATA 调 `/x/player/v1` | 被风控返 HTML（412），不是 JSON |
| 工具 Selenium（hover+click 字幕按钮） | 找不到 `.bpx-player-ctrl-subtitle-result`，B 站 DOM 改版 |
| 工具 Playwright 读 `__INITIAL_STATE__` | `subCount: 0` |
| **本项目 CDP + 真身页面上下文 fetch** | ✅ 6 条轨签名 URL 全部拿到 |

本文档 §3.1「身份真实性」那一节的论点，这次是被**反过来验证**的：不是"看到用户的主页"，
而是"**同一个 API，requests 发被风控，真身页面里发就正常**"。真身的浏览器指纹 + 实时 cookie
是绕不过去的，单独拎 SESSDATA 出来不够。

### 9.3 本次遵守的规范（对照 AGENTS.md）

| 规范 | 执行 |
|---|---|
| §9 真身优先 · Tab 化 | ✅ 真身在跑（`/json/version` 通），开自己的 tab，用完关；没另起任何实例 |
| §4.2 不关用户 tab | ✅ 用户自己开着的那个视频页 tab（`AA6DD6E9…`）全程没碰 |
| §5 cookie 不出明文 | ✅ 只看 `Storage.getCookies` 的 name/domain/expires 元数据，没取 value |
| §3.1 协议层唯一 | ✅ 外部脚本 `import cdp_utils`，没复制 `cdp_send` |

### 9.4 发现的一个细节：session 不持久

`Target.attachToTarget` 拿到的 `sessionId` **只在同一条 websocket 连接内有效**。
本次第一段脚本把 sessionId 写到临时文件，第二段脚本新开 `CDP()` 再用 → `Session with given id not found`。
正确做法：每次新连接都要重新 `attachToTarget`。已在 `fetch_subtitle_via_qqbrowser.py` 里按单连接全流程实现。

### 9.5 对本文档的补充

§六 末尾那段"用户在客户端里直接说「打开 minimax 官网截图给我」"是 **MCP 工具层**的用法。
本次是**脚本层**直接 `import cdp_utils`，没经过 `mcp_server.py`。两种用法都合法，
区别是：走 MCP 适合对话式临时操作；走脚本适合固化成可重复的流水线（像字幕抓取这种）。