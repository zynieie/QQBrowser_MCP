# Browser MCP — AI 真·掌控浏览器

> **定位**：这不是"AI 沙盒浏览器"，是"AI 接管用户本机的真实浏览器"。
> **层级**：**真·掌控类**（与"cookie 提取类"严格分开）
> **来源**：从 `qq_browser_cookie\` 的纯 CDP 路线升级而来，2026-08-17 拆分独立

---

## 🎯 核心思想

普通 MCP（Playwright MCP / BrightData MCP / Jina MCP）让 AI 用**自己启动的无头浏览器**，与用户本人隔离。
**本项目让 AI 直接接管用户本机的真实浏览器**（QQBrowser / Chrome / Edge 都行），继承全部登录态。

| 维度 | 普通 MCP | Browser MCP（本项目） |
|------|----------|---------------------|
| 浏览器 | AI 自起无头 Chromium | **用户本人的 QQBrowser** |
| 登录态 | MCP 自维护沙盒 cookie | **继承真实浏览器的已登录域名**（历史实测 975+） |
| 身份 | 假用户 | **真实登录身份**（B 站 已登录账号 等） |
| 持久性 | 进程退出即丢失 | QQBrowser 长期运行，cookie 自动续期 |
| 接管方式 | MCP server 控制自己浏览器 | **CDP 直接 attach 用户浏览器** |

---

## 🚀 能力清单

| 能力 | 实现 | 状态 |
|------|------|------|
| 新开 tab 跳 URL | `Target.createTarget` + `Page.navigate` | ✅ |
| 截图 | `Page.captureScreenshot` | ✅ |
| 读 cookie | `Storage.getCookies`（browser-level，无需 attach page） | ✅ |
| 写 cookie / 注入 JS | `Network.setCookie` / `Runtime.evaluate` | ✅ |
| 元素点击 / 填表 | `Runtime.evaluate` 派发 DOM 事件 | ⚠️ 对 React/Vue SPA 不可靠（V-G03 未解决） |
| 标准 MCP 协议 | `mcp_server.py`（JSON-RPC over stdio，仅依赖 `websocket-client`） | ✅ |

> ⭐ **Cookie 读取为什么用 `Storage.getCookies` 而不是 `Network.getAllCookies`**：
> `Network.getAllCookies` 是 page 域方法，必须先 attach 到某个 target；`Storage.getCookies`
> 是 browser-level 命令，可在任意会话调用，还能按 `browserContextId` / `urls` 过滤，
> 行为更接近"读整个浏览器"。本项目 2026-09-29 起统一走 `Storage.getCookies`。

---

## 📂 目录结构

```
QQBrowser_MCP\
├── README.md · AGENTS.md · SKILL.md    # 入口 · 红线规范（先读）· AI 手册
├── mcp_server.py                       # 标准 MCP server（9 个工具）
├── src\                                # cdp_utils.py（⭐ 唯一协议实现）+ 演示/工具脚本
├── 网站快捷换号\                        # 账号 cookie 快照/切换（DPAPI 加密，accounts/ 已 gitignore）
├── tests\                              # 单元测试 + E2E + RUN.md / VERIFICATION.md
├── docs\                               # 历史调查日志（只读，已脱敏）
└── output\                             # 产物目录（运行时生成，.gitignore 排除）
```

每个文件的用途速查：`SKILL.md` §10。

> **本公开仓库只收录 MCP 核心**（server + 协议层 + cookie 工具 + 账号快照工具 + 测试 + 脱敏文档）。
> 以下内容仅保留在本机、**不随仓库分发**（`.gitignore` 已排除）：
> `data\qqbrowser_instance\`（浏览器 profile，含登录态）、`output\`（截图 / cookie 导出 / 登录二维码）、
> `decompile\` 与 `外置插件\`（第三方厂商产物）、`docs\ALL_BOOKMARKS_*.txt`（个人书签快照）、
> 以及 `src/` `tests/` 下的个人任务脚本与探针。

---

## 🛠️ 前置条件

1. **QQBrowser 必须带 debug port 启动**（**由机主执行**；AI 不得自行另起浏览器实例，见 `AGENTS.md` §9）
   ```
   C:\Program Files\QQBrowser\QQBrowser.exe --remote-debugging-port=9222 --remote-allow-origins=*
   ```
   > 端口没开时：`mcp_server.py --check` 退出码 1（**预期行为**）；但 MCP server 本身仍能启动
   > （懒连接）—— `initialize` / `tools/list` / `ping` 正常应答，只有工具调用返回 `isError`
   > 并附"请让机主重启浏览器并带上端口"的提示。
2. **Python 依赖**（运行期唯一第三方依赖是 `websocket-client`）
   ```bash
   pip install -r requirements.txt
   ```

---

## 🏃 快速开始

### 自检（只读，不新建 tab；需浏览器已带端口运行）

```bash
python mcp_server.py --check
# CDP 可达: Chrome/138.0.7204.0      ← 以下为 2026-11-27 实测样本
# tab 数 : 9
# 工具   : list_tabs, open_tab, eval_js, ...
```

### 只读列 tab（同样不新建 tab）

```bash
python mcp_server.py --tabs
```

### E2E smoke（临时开一个 example.com tab，跑完自动关）

```bash
python tests/e2e_smoke.py
```

### 演示：接管浏览器打开 minimax 官网

```bash
python src/demo_open_minimax.py
```

**实测输出**（2026-08-17 历史样本，target 数随浏览器状态变化）：
```
[1/5] GET http://localhost:9222/json
  当前 51 个 target
[3/5] Target.createTarget
  [OK] 新 tab: 4AFF899ADCFD1C4F126F602C720BA654
[4/5] Page.navigate  ->  https://minimaxi.com
  [page] MiniMax ||| https://minimaxi.com/
  [h1]   MiniMax
[5/5] Page.captureScreenshot
  [OK] 已保存: ...\output\minimax_open_proof.png
```

截图证据：`output/minimax_open_proof.png` —— MiniMax 主页在真实 QQ 浏览器里渲染
（`output/` 为运行时产物目录，已 gitignore，不随仓库分发）。

---

## 🔌 MCP Server

`mcp_server.py` 是标准 JSON-RPC over stdio（协议 `2024-11-05`），自身零第三方依赖
（运行期通过 `cdp_utils` 需要 `websocket-client`）。

**已实现的方法**：`initialize` · `tools/list` · `tools/call` · `ping` ·
`resources/list`（空）· `prompts/list`（空）· `notifications/initialized` ·
`notifications/cancelled`。未实现的方法返回 JSON-RPC `-32601`。

**注册示例**（路径按实际客户端调整；注册后需在客户端里启用/信任）：

```json
{
  "mcpServers": {
    "qqbrowser": {
      "command": "python",
      "args": ["<你克隆下来的仓库路径>\\mcp_server.py"],
      "env": { "PYTHONIOENCODING": "utf-8" }
    }
  }
}
```

### 9 个工具

> 参数默认值已写进 `inputSchema`，客户端可直接读到（下表与 schema 一致）。

| 工具 | 参数 | 说明 |
|------|------|------|
| `list_tabs` | `pattern`="" | 列出页面 tab |
| `open_tab` | `url`(必填), `wait`=3, `screenshot`="", `keep`=true | 新开 tab；`keep=false` 用完自动关 |
| `eval_js` | `expr`(必填), `tab_id`="", `wait`=0, `await_promise`=false | 执行 JS 并取值 |
| `read_cookies` | `domain_filter`="" | ⭐ 只返回域名/名/长度，不返回明文 |
| `get_cookie` | `name`(必填), `domain_filter`="" | ⭐ 取单条明文（敏感，按需调用） |
| `set_cookie` | `name`/`value`/`domain`(必填), `path`="/" | 注入 cookie |
| `screenshot` | `tab_id`="", `name`="mcp_shot.png", `full`=false | 存到 `output/`（`name` 只取文件名） |
| `close_tab` | `tab_id`(必填) | 关 tab |
| `wait_text` | `needle`(必填), `tab_id`="", `timeout`=20 | 轮询等待文本出现 |

### Cookie 安全策略

`read_cookies` 与 `get_cookie` **分离**是刻意的：
- `read_cookies` 是"体检"用途，默认走**元数据模式**（域名+名称+长度），
  避免一次调用就把几百条凭证明文拉进对话上下文。
- `get_cookie` 才是"取凭据"用途，一次只取一条，且必须显式点名。
- 两者都**不写文件**。

> ⚠️ **安全边界提醒**：`eval_js` 能在真实登录态页面执行任意 JS，
> 等价于完全控制该浏览器。只应把本 MCP 交给可信客户端；
> 不要把它暴露到网络端口，也不要让不可信 agent 调用。

---

## 🔁 网站快捷换号（cookie 快照 / 切换）

把某站点**当前登录态**存成 DPAPI 加密快照，换号时写回，省掉反复扫码 / 过验证。

```bash
cd 网站快捷换号
python accswitch.py snapshot A_主号 --domain bilibili.com
python accswitch.py switch A_主号                 # dry-run，只看计划
python accswitch.py switch A_主号 --apply --reload  # 真正切换
```

- **只动目标站点作用域内的 cookie**，其余登录态一条不碰
- `switch` 默认 dry-run、写前自动备份、输出永不含 cookie 明文；快照仅存 DPAPI 密文
- 每个账号需先在浏览器里真实登录一次才能快照；**不绕过验证码 / 风控**
- 完整用法与已知限制：[网站快捷换号/README.md](网站快捷换号/README.md)

---

## 🧭 位置、Cookie 与隔离约定

进入本项目前先读 [AGENTS.md](AGENTS.md)。三条最容易踩的：

1. **文件只能放项目内**：运行时脚本 `src/`、测试 `tests/`、产物 `output/`、
   临时脚本 `_tmp/` 或 `%TEMP%`。禁止盘根、桌面、`C:\Users\...\草稿`。
2. **Cookie 分三档用**：体检（元数据）→ 取单条 → 导出（项目内）。
   明文不进对话/日志/commit。详见 `SKILL.md` §15。
3. **一律用真身 tab 化操作**：AI **不得**另起浏览器实例、不得新建 profile 绕路
   （`AGENTS.md` §9，最高优先）。真身没带 9222 时**报告并等待机主重启**，
   不要自行顶替。隔离实例仅在机主明确要求时由机主自己启动，详见 `SKILL.md` §16。

---

## 🔍 与 qq_browser_cookie 项目的分工

| 项目 | 定位 | 能力 |
|------|------|------|
| `qq_browser_cookie\` | **Cookie 提取** | 拿 cookie 转 requests dict |
| `QQBrowser_MCP\` | **浏览器控制** | 开 tab / 跳 URL / 截图 / 注入 JS / 读写 cookie |

两者**底层都用 CDP**，但解决的问题不同：
- `qq_browser_cookie`：cookie **即产物**，离浏览器用
- `QQbrowser_mcp`：浏览器**即产物**，AI 在浏览器里操作

---

## 🔮 路线图

- [x] 包装成标准 MCP server（2026-09-29）
- [x] 读 cookie / 写 cookie / `cdp_send` 去重（2026-09-29 ~ 2026-11-27）
- [x] 协议补全：`ping` / `resources/list` / `prompts/list` + schema 默认值 +
      连接失败可操作提示（2026-12-05）
- [ ] 补 V-E03/E04/E05 三个 E2E（L2/L3/L4 场景）
- [ ] 升级 Playwright ≥1.50，或改用 `Input.dispatchMouseEvent` 做真实点击（V-G03）
- [ ] `--watch` 模式：实时监听 tab 变化
- [ ] 多浏览器支持：Chrome / Edge / Firefox（各自 CDP 端口）

---

## 📜 版本记录

- **v0.5 (2026-12-05)**：新增 `网站快捷换号/`（cookie 快照 / 切换，DPAPI 加密，dry-run + 自动备份）；
  单测 17 → **34 项全通过**；文档同步新目录与计数。
- **v0.4 (2026-12-05)**：协议补全（`ping` / `resources/list` / `prompts/list`）；
  工具 schema 补齐默认值；CDP 连接失败改为可操作提示；全部文档按代码实测校正。
- **v0.3 (2026-11-27)**：修复 pytest 崩溃（cdp_utils import 副作用）；`cdp_send` 收敛到单一协议层；
  MCP 响应补 `result` 包装；测试 17/17 通过；文档与实现对齐。
- **v0.2 (2026-09-29)**：标准 MCP server + `Storage.getCookies` 读 cookie + `Network.setCookie` 写 cookie。
- **v0.1 (2026-08-17)**：从 qq_browser_cookie 拆分，纯 CDP 演示 minimax 官网打开成功 ✅
- **v0.6 (2026-12-13)**：开源发布准备 —— 公开仓库只保留 MCP 核心；
  本机路径 / 真人姓名 / 账号标识全部脱敏，产物与厂商资源改为 gitignore 排除。
- **v0.7 (2026-12-20)**：公开仓库收敛 —— 移除预生成的分析产物与写死的测试字面量（改由测试运行时即时生成 / 打印）；
  `src/` `tests/` `docs/` 改为白名单收录，未列出的本机脚本与产物默认不入库；文档同步。
