# QQBrowser MCP — Skill 手册

> **触发场景**: 用户提到"接管 QQ 浏览器"、"Browser MCP"、"用我的浏览器"、"帮我开 tab 截图"等关键词时优先查阅本文件。
> **优先级**: `AGENTS.md`（红线）> 本文件 > `README.md`。
> **编号说明**: 2026-11-28 压缩去重，原 §13/§14（BDUSS+ORB 全文）归档至 `docs/BDUSS_ORB_INVESTIGATION_2026_09_29.md` 并入 §7；原 §12 工具表归并至 `README.md`；§12–§14 编号保留空缺，以免外部引用错位。
> **目标**: AI 在 5 分钟内全面掌握这个 MCP，不靠 trial-and-error。

---

## 1. 项目定位

**QQBrowser MCP = 纯 CDP 接管本机真实 QQ 浏览器，继承真实登录态**（历史实测 975+ 已登录域名、B 站 已登录账号 等真实身份）。

- **不**是 Playwright/BrightData/Jina MCP 那种"AI 沙盒浏览器"
- **不**是 `qq_browser_cookie` 那种"拿 cookie 转 requests"
- **是**"AI 借尸还魂到用户真身浏览器"

深度对比见 `docs/MCP_BEYOND_REGULAR.md`。

---

## 2. 启动前置（30 秒必读）

> ⚠️ **浏览器必须由机主自己启动**。AI 不得另起任何带调试端口的浏览器实例、
> 不得新建 profile 绕路（`AGENTS.md` §9，最高优先）。

```powershell
# 机主执行：启动 QQBrowser 21.7（真身），9222 端口接管
& "C:\Program Files\QQBrowser\QQBrowser.exe" `
  --remote-debugging-port=9222 `
  --remote-allow-origins=*

# 验证端口 + 接管
(Invoke-WebRequest 'http://localhost:9222/json/version' -UseBasicParsing).Content
(Invoke-WebRequest 'http://localhost:9222/json' -UseBasicParsing).Content
```

**端口没开时会发生什么**（2026-12-05 实测）：
- `mcp_server.py --check` → 退出码 1（预期）
- MCP server 本体**仍能启动**（懒连接）：`initialize` / `tools/list` / `ping` /
  `resources/list` / `prompts/list` 正常应答
- 工具调用返回 `isError`，文本为"无法连接 CDP…请让机主重启浏览器并带上端口"
- **正确处置**：报告现状并等待机主，不要自行另起实例顶替

**严禁操作**:
- ❌ 杀掉 QQBrowser 后重启（会丢当前 tab）
- ❌ AI 自行另起浏览器实例 / 新建 `--user-data-dir`（`AGENTS.md` §9）
- ❌ 写临时文件到 `C:\Users\...\草稿\`（放项目内 `_tmp/` 或 `%TEMP%`）

---

## 3. 核心能力 × 缺口状态

| 能力 | 实现 | 演示入口 | 状态 |
|------|------|----------|------|
| 新开 tab + 跳 URL | `Target.createTarget` + `Page.navigate` | `demo_open_minimax.py` / `open_tab` | ✅ |
| 截图 | `Page.captureScreenshot` | `CDP.screenshot` / `screenshot` | ✅ |
| 读 cookie | `Storage.getCookies`（browser-level，免 attach） | `demo_read_cookie.py` / `read_cookies` | ✅ V-G01 |
| 写 cookie | `Network.setCookie` | `mcp_server.set_cookie` | ✅ V-G02 |
| 注入 JS | `Runtime.evaluate` | `eval_js` / 各演示脚本 | ✅ |
| 元素点击 / 填表 | 目前仅 JS 派发 DOM 事件 | `src/` 下的注入示例 | ⚠️ **V-G03 未解决**（React/Vue SPA 不可靠；需 Playwright ≥1.50 或 `Input.dispatchMouseEvent`） |
| 协议代码唯一化 | `src/cdp_utils.py` | — | ✅ V-G04（2026-11-27 复核后真正完成，详见 §9 待办） |

> ⭐ **为什么读 cookie 用 `Storage.getCookies` 而不是 `Network.getAllCookies`**:
> 后者是 page 域方法，必须先 attach 到某个 target，且在 browser-level WS 上直接报错;
> 前者任意 session 可调，还支持 `browserContextId` / `urls` 过滤，更接近"读整个浏览器"。

---

## 4. L1-L4 演示脚本

| 难度 | 脚本 | 流程要点 | 状态 |
|------|------|----------|------|
| **L1** | `src/demo_open_minimax.py` | 列 targets → 建tab → navigate → title/h1 → 截图 → 关tab | ✅ |
| **L2** | `src/amap_nanshan.py` | L1 + JS 注入搜索框/回车/点下拉 + AMap `setCenter` 强制定位 | ⚠️ 本机脚本，未随本仓库分发 |
| **L3** | `src/find_ox_alpha.py` | L1 + 文本搜索 + `scrollIntoView` + 双截图 | ⚠️ 本机脚本，未随本仓库分发 |
| **L4** | `src/fetch_ox_alpha.py` | L1 + `wait_for_text()` 轮询 + 抓 `<pre>` + 结构化提取 | ⚠️ 本机脚本，未随本仓库分发 |

> L2-L4 是本机的一次性任务脚本（依赖具体页面选择器，会随站点改版失效），
> 属于个人使用轨迹，**未收录进本公开仓库**；`cdp_utils` 能力可自行照 L1 扩展。

**新脚本模板**见 `AGENTS.md` §3.1（禁止复制协议代码，`test_no_cdp_send_duplication` 会扫描）。
`cdp_utils` API：`cdp_send`（协议层）/ `CDP`（`targets` `pages` `new_tab` `attach` `detach` `evaluate` `screenshot` `close_tab` `close`）/ `wait_for_text` `wait_ready` `setup_console` `safe_output_name`。

**其他脚本**（非 L1-L4 演示）：

| 脚本 | 用途 |
|------|------|
| `src/demo_read_cookie.py` | 读 cookie：默认元数据 / `--host` 过滤 / `--dump` 单条明文 / `--save`（强制 `output/` 内） |
| `src/pan_login_helper.py` | 百度网盘登录态探测（开 tab → 读 DOM → 可选抓 cookie） |
| `网站快捷换号/accswitch.py` | 账号 cookie 快照 / 切换（`snapshot` / `switch` 默认 dry-run / `verify`），见 §15.7 |

---

## 5. 验收状态（2026-12-05 实测）

- L0 单元 **34/34 PASS**（pytest 与 `tests/_runner.py` 双路径）
- E2E **V-E01 + V-E02 PASS**（example.com，2026-12-05 复跑，截图均 > 5KB 阈值）；V-E03/E04/E05 未建
- 协议层：`ping` / `resources/list` / `prompts/list` 已支持（2026-12-05）
- 缺口：V-G01/G02/G04 已解决，**仅剩 V-G03**
- ⚠️ 历史敏感产物隔离在 `output/_sensitive_quarantine_20261127/`
- ⚠️ **当前 9222 未监听**（浏览器未带端口运行）→ `--check` 退出码 1、E2E 打印 `[SKIP]`，
  均为预期行为；需机主带端口重启浏览器后复跑

**5 分钟验收**：`tests/_runner.py` → **机主**带端口启动浏览器 → `tests/e2e_smoke.py`
→ 看 `output/e2e_smoke_proof.png`。
完整 18 项清单见 `tests/VERIFICATION.md`；命令手册见 `tests/RUN.md`。

---

## 6. 调查日志①：书签/壁纸"14 个月前"之谜（2026-08-27，已定性）

- 现象：接管后 chrome://bookmarks 只有 0 个书签，像接到旧 profile。
- 定性：❌ 不是旧 profile、不是隔离实例；✅ 是 **QQBrowser 21.7 自身 bug** —— 真书签存 `Bookmarks_01`（QBCI 二进制，当天更新 301KB），渲染却只读占位 `Bookmarks`（Chrome JSON，2026/2 冻结）。
- 壁纸同理：真数据在 `Local Storage\leveldb\*.ldb`（当天更新），目录层时间显示偏老而已。
- 证据：`output/chrome_bookmarks_real.png`（本地产物）、`tests/probe_bookmarks.py`（本机探针，未收录）。
- 完整日志：`docs/BOOKMARKS_WALLPAPER_INVESTIGATION_2026_08_27.md`

---

## 7. 调查日志②：百度网盘 BDUSS + ORB 拦截（2026-09-29，已止步）

**问题**：转存网盘资源必须有网页端 `BDUSS`（唯一硬凭据，`access_token` 顶不了）。

| 尝试 | 结果 |
|------|------|
| 本机 Chrome / 115Chrome / Quark | ❌ 无登录态或无 BDUSS |
| 本机 Edge | ❌ cookie 是 `v20` App-Bound 加密，DPAPI 解不开 |
| 网盘客户端 Electron profile | ❌ 根本没有 Chromium profile（登录态在自研加密 `PersonalSetting.xml`/`XepConfig.dat`） |
| Windows 凭据管理器 | ❌ `CredEnumerateW` access violation |
| QQ 浏览器 CDP | ⏳ 唯一可行路径 → 被 ORB 拦死（下） |

**ORB 拦截**：`pan.baidu.com/disk/main` 下 93 个传输全部 `net::ERR_BLOCKED_BY_ORB`，整页 0 个 `<input>`，pass SDK 没加载；reload/换选择器/Playwright 全无效 —— **网络层拦截，不是 CDP/时序问题**。`/v2/` 接口已全线废弃，新架构走 `passport.baidu.com/passApi/js/wrapper.js` 运行时动态拼装。可行解法：换浏览器开 CDP 取 cookie / 手机扫码 / hook `wrapper.js` 逆向。

> ⭐ **页面能导航、标题正确、但目标组件永远为空 + 大量 `ERR_BLOCKED_BY_ORB` → 别再调 JS/选择器/时序，直接换内核或走 HTTP 层。**

完整排查日志：`docs/BDUSS_ORB_INVESTIGATION_2026_09_29.md`

---

## 8. 关联项目（避免重复造轮子）

| 项目 | 定位 | 关系 |
|------|------|------|
| `qq_browser_cookie\` | 拿 cookie 转 requests dict | 不接管浏览器 |
| `<兄弟项目目录>\claude-browser\` | Node Playwright 启新浏览器 | 隔离，非真身接管 |
| `<兄弟项目目录>\Nas_mcp\` | Selenium 管 NAS | 无关 |
| **本项目** | **接管 QQ 浏览器真身** | CDP + websocket-client |

铁律（解释器/位置/删除/大改动流程）统一见根目录 `AGENTS.md`。

---

## 9. 待办（TODO）

- [x] V-G01 读 cookie（2026-09-29 `demo_read_cookie.py`）
- [x] V-G02 写 cookie（2026-09-29 `mcp_server.set_cookie`）
- [x] 标准 MCP server（2026-09-29）
- [x] V-G04 协议收敛（2026-11-27 真正完成；此前 6 个脚本仍各自复制 `cdp_send` 且 import 改 stdout 导致 pytest 崩溃）
- [x] `requirements.txt`（2026-11-27）
- [x] 协议补全 `ping` / `resources/list` / `prompts/list` + schema 默认值 +
      连接失败可操作提示（2026-12-05）
- [x] 诊断类脚本合规化：关 tab / 用 `OUTDIR` / 去掉 import 副作用（2026-12-05）
- [x] `网站快捷换号/`：cookie 快照 / 切换工具，DPAPI 加密，dry-run + 自动备份，单测 17 项（2026-12-05）
- [ ] **近期**: 补 V-E03（L2 amap）/ V-E04（L3 find）/ V-E05（L4 fetch）三个 E2E
- [ ] **中期**: Playwright ≥1.50 或 `Input.dispatchMouseEvent`（V-G03，唯一剩余缺口）
- [ ] **待办**: 修 `<兄弟项目目录>\反编译百度网盘\tools\check_auth.py` 硬编码错误 `CLIENT_ID/CLIENT_SECRET`（已确认导致误判"凭据失效"）

---

## 10. 关键文件路径速查

```
QQBrowser_MCP\
├── README.md                                   # 项目入口
├── AGENTS.md                                   # ⭐ 红线规范（优先级最高）
├── SKILL.md                                    # 本文件（AI 上手手册）
├── mcp_server.py                               # 标准 MCP server（9 工具）
├── requirements.txt
├── src\
│   ├── cdp_utils.py                            # ⭐ 唯一 CDP 协议实现
│   ├── demo_open_minimax.py                    # L1（开 tab → 跳转 → 截图）
│   ├── demo_read_cookie.py                     # 读 cookie（元数据/单条明文）
│   └── pan_login_helper.py                     # 百度网盘登录态探测
├── tests\
│   ├── RUN.md                                  # 一键验收手册
│   ├── VERIFICATION.md                         # 18 项验收清单
│   ├── test_cdp_protocol.py                    # 协议层单元测试（5）
│   ├── test_cdp_helpers.py                     # 工具层单元测试（9）
│   ├── test_skill_coverage.py                  # 元测试（3）
│   ├── test_account_switch.py                  # 账号快照工具单测（17）
│   ├── _runner.py                              # 备用 runner（pytest 已可正常用）
│   ├── e2e_smoke.py                            # V-E01（5 步 smoke）
│   ├── e2e_l1_demo.py                          # V-E02（L1 流程复现）
│   └── coverage.json                           # 元测试生成物（12 项 CDP 命令）
├── 网站快捷换号\                              # 账号 cookie 快照/切换（用法见该目录 README）
│   ├── accswitch.py                            # CLI：list / snapshot / switch / verify / remove
│   ├── switcher.py                             # 纯逻辑（作用域 / 计划 / 写入），可单测
│   ├── vault.py                                # DPAPI 加密存储
│   └── accounts\                               # 快照（密文，gitignore，敏感）
├── docs\                                       # 历史调查日志（只读）
└── output\                                     # 截图 + JSON 证据（敏感文件见 _sensitive_quarantine_20261127/）
```

> **未收录进本仓库的本地目录**（本机保留，`.gitignore` 排除）：
> `data\qqbrowser_instance\`（隔离实例）、`decompile\`（第三方厂商反编译产物）、
> `外置插件\`（外置硬件驱动逆向模块）、`output\`（截图与导出产物）、
> 以及 `src/` `tests/` 下的个人任务脚本与探针。
> 公开仓库只保留 MCP 核心、工具、测试与脱敏后的文档。

---

## 11. MCP Server 要点（2026-09-29 增量，2026-11-27 / 2026-12-05 修正）

- `mcp_server.py`：JSON-RPC over stdio，协议 `2024-11-05`，自身零第三方依赖
  （运行期通过 `cdp_utils` 需要 `websocket-client`）。
- **响应必须包 `result`**（`{"jsonrpc":"2.0","id":N,"result":{...}}`）—— 旧版把 `tools`/`protocolVersion` 放顶层，不符合 MCP 规范，客户端拒收。
- **懒连接**：浏览器没开也能启动，首次工具调用才连 CDP。
- **已实现方法**（2026-12-05 实测）：`initialize` · `tools/list` · `tools/call` ·
  `ping` · `resources/list`（空）· `prompts/list`（空）·
  `notifications/initialized` · `notifications/cancelled`；其余返回 `-32601`。
- **schema 默认值**：`inputSchema` 已声明全部默认值（如 `screenshot.name="mcp_shot.png"`、
  `wait_text.timeout=20`、`set_cookie.path="/"`），客户端可直接读取。
- **连接失败提示**：工具调用返回 `isError`，文本为
  "无法连接 CDP…请让机主重启浏览器并带上端口（原始错误：…）"。
- **9 个工具签名与注册 JSON**：见 `README.md` "🔌 MCP Server" 一节（唯一权威，本文件不重复表格）。
- ⚠️ 新注册的 MCP **不会自动激活**，需在连接器管理页点"信任"。
- 首跑实测（2026-09-29）：335 条 cookie / 92 域名；`.pan.baidu.com` 18 条但无 BDUSS（见 §7）。
  2026-11-27 复核：444 条 / 123 域名（随浏览器状态变化）。

---

## 15. Cookie 使用规范（高效 + 安全）

### 15.1 三档用法，按需升级

| 档位 | 入口 | 拿到什么 | 什么时候用 |
|------|------|----------|-----------|
| **体检** | `read_cookies(domain_filter)` / `demo_read_cookie.py --host baidu` | 域名 / 名字 / 长度 / httpOnly | 先看有没有、在哪、叫什么 |
| **取单条** | `get_cookie(name, domain_filter)` / `--dump BDUSS` | 单条明文 | 明确知道要哪个凭据 |
| **导出** | `demo_read_cookie.py --save output/xxx.json` | 文件（强制 output/ 内） | 需要批量交给脚本/requests |

> ⭐ 默认永远从"体检"开始。**不要一上来就全量明文。**

### 15.2 高效定位流程（5 步）

1. **看域名**：`read_cookies(domain_filter="baidu")`，确认目标域在不在
2. **看名字**：同一次返回里看 `name` / `len` / `httpOnly`
3. **取单条**：`get_cookie("BDUSS", "baidu")`
4. **用**：只把这一条传给下游（requests / curl / 脚本）
5. **弃**：用完不落盘；需要落盘就 `--save output/...`（代码已强制 output/ 内 + gitignore）

### 15.3 代码示例：只取一条，不污染上下文

```python
from cdp_utils import CDP

c = CDP()
try:
    cks = c.send("Storage.getCookies").get("cookies", [])
    hit = [x for x in cks
           if x.get("name") == "BDUSS" and "baidu" in x.get("domain", "")]
    if not hit:
        raise SystemExit("这个浏览器没登过百度网盘")
    bduss = hit[0]["value"]          # 只把这一条交给下游
    # requests.get(url, cookies={"BDUSS": bduss})
finally:
    c.close()
```

### 15.4 红线

- ❌ 明文**不进对话、不进日志、不进 md、不进 commit**
- ❌ 不要 `read_cookies()` 后把几百条全量贴出来
- ❌ 不要用 `document.cookie` 代替 `Storage.getCookies`（前者拿不到 `httpOnly`，登录态关键 cookie 往往正是 httpOnly）
- ✅ 导出文件只放 `output/`；分享截图/日志前先检查有没有 cookie、二维码、账号名

### 15.5 常见失败判据

| 现象 | 结论 |
|------|------|
| 目标域名下**没有**目标 cookie | 这个浏览器**没登过**，别再折腾加密格式 |
| 只有 `BAIDUID` 没有 `BDUSS` | 只是访客态，不是登录态 |
| `document.cookie` 里看不到 | 正常，httpOnly 本来就不暴露给 JS |
| Edge/Chrome 的 cookie 解不开 | 可能 `v20` App-Bound 加密 → 让该浏览器开 CDP，走本 MCP |

### 15.6 敏感产物

统一隔离在 `output/_sensitive_quarantine_20261127/`（`cookie_baidu.json`、`pan_cookies.json`、登录二维码截图），已进 `.gitignore`；任何 `--save` 导出同样敏感。不要随手复制/外发。

### 15.7 账号快照 / 换号（推荐做法）

需要"保存某站点登录态、之后一键切回"时，**不要手写脚本导出 cookie**，统一用
`网站快捷换号/accswitch.py`：快照只存 **DPAPI 密文**（`accounts/`，已 gitignore），
`switch` **默认 dry-run**、写前自动备份、只动作用域内 cookie、输出永不含 value。
每个账号需先在浏览器里真实登录一次；工具**不绕过**验证码/风控。
完整说明：`网站快捷换号/README.md`。

---

## 16. 隔离模式：必须清楚自己在操作谁

> ⛔ **AI 的硬约束（`AGENTS.md` §9，最高优先，2026-11-28 机主纠偏）**：
> **一律在真身上以 tab 方式操作**。AI 不得另起任何带调试端口的浏览器实例、
> 不得新建 `--user-data-dir` / 临时 profile 绕路（包括"为了干净环境""为了不碰真身"）。
> 真身没带 9222 → **报告并等待机主**，不得自行顶替。
> 隔离实例**仅在机主明确要求时、由机主自己启动**。

### 16.1 两种模式

| | 真身（默认） | 隔离（deprecated） |
|---|---|---|
| 启动 | 不带 `--user-data-dir` | `--user-data-dir=data/qqbrowser_instance` |
| profile | 用户真实 profile | 一年前的隔离 profile |
| 登录态 | **真实账号** | 干净/旧状态 |
| 适用 | 日常接管、需要登录态 | 实验、演示、避免污染真身 |
| 风险 | 操作会真实生效 | 没有登录态，可能误导结论 |

### 16.2 怎么确认当前接的是谁

```bash
curl http://localhost:9222/json/version
```

看 `webSocketDebuggerUrl`：含 `qqbrowser_instance` → **隔离**；不含 → **真身**。

### 16.3 哪些场景"本该"隔离 —— 但 AI 不得自行切换

以下操作在真身上有风险（可能污染账号、触发风控）。按 §9，AI **不能**靠另起实例规避，
正确处置是：**先报告风险 → 由机主决定**（机主手动切隔离实例 / 授权 / 或放弃该操作）。

- 执行**来源不明 / 实验性** JS
- 可能触发**风控**的批量操作（关注、点赞、发送、频繁导航）
- 需要**干净 profile** 的演示或测试
- 不想让操作出现在真实账号历史里

### 16.4 真身模式红线

- ❌ 不删 cookie、不退出登录、不改账号设置
- ❌ 不批量关注/点赞/发送/私信；不对未知页面执行写操作
- ❌ 不关用户已有的 tab、不杀进程
- ✅ 操作前说明目的；操作后报告开了哪些 tab、是否已关闭；只关自己 `Target.createTarget` 出来的 tab

### 16.5 切换步骤（**仅机主执行，AI 不得执行任何一步**）

1. 机主先关闭当前 QQBrowser 实例（不要杀进程）
2. 机主再带 `--user-data-dir=...` 启动
3. 确认 `webSocketDebuggerUrl` 已变化；❌ 不要让两个实例抢 9222

### 16.6 操作前检查清单

- [ ] 我接的是**真身**（AI 只走真身 tab 化），且已确认它带 9222
- [ ] 我知道这次操作会不会写数据（cookie / 表单 / 账号动作）
- [ ] 我开的 tab 记了 targetId，用完会关
- [ ] 我没有碰用户已有的 tab
- [ ] 产物只写到 `output/`

---

## 17. 位置规范（摘要，完整版见根目录 `AGENTS.md`）

`src/` 运行时脚本（必须 import `cdp_utils`）· `tests/` 测试 · `output/` 产物 · `_tmp/`|`%TEMP%` 临时 · `output/backup/` 备份 · `docs/` 历史只读。

**绝对禁止**：盘根创建、写 `C:\Users\...\草稿`、改真实 profile、cookie 明文出 `output/`。

> 代码层护栏：`cdp_utils.safe_output_name()` 只取 basename；`demo_read_cookie.py --save` 强制 output/ 内。

---

**作者**: 维护者
**日期**: 2026-08-27(初版) / 2026-09-29(V-G01/G02/G04 + MCP server + BDUSS 实战) / 2026-11-27(复核 + 测试修复) / 2026-11-28(压缩去重，调查日志归档至 docs/) / 2026-12-05(协议补全 + 全文档按代码实测校正)
