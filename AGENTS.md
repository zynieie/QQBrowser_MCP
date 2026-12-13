# QQBrowser MCP — 项目内修改与调用规范

> 适用范围：所有进入本目录的 AI / 人类协作者。
> 优先级：本文件 > `SKILL.md` > `README.md`；全局安全规则始终优先。
> 目标：**不写错位置、不误用真身浏览器、不泄露 cookie、不复制协议代码。**

---

## 0. 先读什么

1. 本文件 —— 边界与红线
2. `README.md` —— 项目定位与能力
3. `SKILL.md` §15 / §16 —— Cookie 使用、隔离模式
4. `tests/RUN.md` —— 怎么跑、怎么验收

---

## 1. 位置硬规则（文件只能放这里）

| 用途 | 唯一允许位置 | 说明 |
|------|--------------|------|
| 运行时脚本 | `src/` | 必须 `import cdp_utils`，禁止复制协议代码 |
| MCP server | 项目根 `mcp_server.py` | 唯一入口，不要另起 server |
| 测试 / 验收 | `tests/` | 单元测试 `test_*.py`，E2E `e2e_*.py` |
| 截图 / JSON 产物 | `output/` | 敏感文件见 §5 |
| 临时脚本 / 草稿 | `_tmp/`（已 gitignore）或系统 `%TEMP%` | 用完即删 |
| 备份 | `output/backup/` | 数据迁移脚本的备份放这里 |
| 账号快照工具 | `网站快捷换号/` | `accswitch.py`（CLI）+ `switcher.py` / `vault.py`；必须 `import cdp_utils`；`accounts/` **只存 DPAPI 密文**（已 gitignore），用法见该目录 README |
| 外置插件逆向 | `外置插件/` | 外置硬件驱动协议逆向分析；**只读**，禁止写设备/刷机；本模块为本地模块，**未收录进公开仓库** |
| 历史调查日志 | `docs/` | **只读**，不要覆盖；公开仓库中已脱敏 |
| 浏览器隔离 profile | `data/qqbrowser_instance/` | deprecated，保留不删；本机目录，**不入库** |

### 绝对禁止

- ❌ 在 `C:\`、`D:\`、`E:\` 等**盘根**创建任何文件或目录
- ❌ 写 `C:\Users\<用户>\草稿`、桌面、下载目录
- ❌ 修改 QQBrowser 真实 profile
  （`%LOCALAPPDATA%\Tencent\QQBrowser\User Data`），除非任务明确要求且先备份
- ❌ 把 cookie 明文写到 `output/` 之外（`demo_read_cookie.py --save` 已在代码层强制 output/ 内）
- ❌ 给 `screenshot(name=...)` 传路径（`cdp_utils.safe_output_name` 只取 basename）
- ❌ 把账号 cookie 快照以**明文**落盘（必须走 `网站快捷换号/vault.py` 的 DPAPI 路径；缺 `pywin32` 时拒绝保存，不许退化成明文）

> 新脚本如果需要写文件，先问自己：**这个路径在项目内吗？** 不在就改。

---

## 2. 解释器与依赖

- **唯一解释器**：本机 Python 3.8（文档统一写作 `python`，实际路径按你的环境替换）
- ❌ 禁止用系统自带的 Python 3.9+（`C:\Program Files\Python38\python.exe` 之类）
- 依赖装进上述 env：`pip install -r requirements.txt`
- 不轻易新增第三方依赖；优先标准库 + `websocket-client`

---

## 3. 修改规范（改代码前看）

### 3.1 协议层唯一

- CDP 协议实现**只在** `src/cdp_utils.py`
- 新脚本必须：

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp_utils import CDP, setup_console

def main():
    setup_console()
    cdp = CDP()
    try:
        ...
    finally:
        cdp.close()
```

- ❌ 禁止再定义 `cdp_send` / `evaluate` / `wait_for_text`
- ✅ `tests/test_skill_coverage.py::test_no_cdp_send_duplication` 会扫描 `src/ + tests/ + mcp_server.py`，重复定义直接 FAIL

### 3.2 改接口必须同步三处

1. `mcp_server.py` 的 `TOOLS` schema
2. `README.md` 的"9 个工具"表（唯一权威，SKILL 不重复表格）
3. `tests/` 里对应断言

### 3.3 改完必须跑

```bash
python -m py_compile src/*.py mcp_server.py tests/*.py
python -m pytest tests/ -q          # 期望 34 passed
python tests/_runner.py             # 期望 PASS=34 FAIL=0
python mcp_server.py --check
```

改了协议层或 MCP 层，再跑：

```bash
python tests/e2e_smoke.py
python tests/e2e_l1_demo.py
```

### 3.4 文档与删除

- 不覆盖历史 `.md`；需要更新时追加"YYYY-MM-DD 复核"段落
- 不主动删文件；删除前列清单并确认
- 敏感产物按 §5 隔离，不要直接 `rm`

---

## 4. 调用规范（操作浏览器前看）

### 4.1 操作顺序

```
--check（只读自检）
  → 只读操作（list_tabs / read_cookies 元数据 / screenshot）
  → 写操作（open_tab / eval_js / set_cookie / close_tab）
```

### 4.2 硬规则

- 操作前先确认当前接的是**真身**还是**隔离实例**（§6）
- 自己开的 tab 必须记录 `targetId`，用完 `close_tab`
- ❌ 不许关用户已有的 tab（只关自己开的）
- ❌ 不许杀 QQBrowser 进程
- ❌ 不许用 `Page.navigate` 覆盖用户当前页面
- `eval_js` 是最高危工具：不执行来源不明的 JS；不在登录态页面做批量操作
- 打开外部 URL 前说明目的；网盘 / 银行 / 邮箱等敏感站点默认只读

---

## 5. Cookie 使用规范（摘要，详见 SKILL §15）

### 三档用法，按需升级

| 档位 | 工具 | 用途 | 是否出明文 |
|------|------|------|-----------|
| 体检 | `read_cookies(domain_filter)` / `demo_read_cookie.py --host` | 看有哪些域名/名字/长度 | ❌ |
| 取单条 | `get_cookie(name, domain_filter)` / `--dump NAME` | 取某个凭据 | ✅ 单条 |
| 导出 | `demo_read_cookie.py --save output/xxx.json` | 批量导出到项目内 | ✅ 文件 |

### 红线

- 明文**不进对话、不进日志、不进 md、不进 commit**
- 禁止一次把几百条 cookie 全量 dump 进上下文
- 先过滤（`domain_filter` / `--host` / `--find-pan`）再取
- 敏感文件只放 `output/`，已被 `.gitignore` 覆盖
- 历史敏感产物统一隔离在 `output/_sensitive_quarantine_20261127/`（含说明 README）
- 账号快照 / 换号统一走 `网站快捷换号/accswitch.py`：`switch` **默认 dry-run**（必须 `--apply` 才写）、写前自动备份、只动作用域内 cookie、输出永不含 value
- 判据：某域名下没有目标 cookie = 这个浏览器没登过，别再折腾加密格式

---

## 6. 隔离模式（摘要，详见 SKILL §16）

> ⛔ **本节受 §9 约束（最高优先）**：AI 一律在真身上 tab 化操作，**不得**另起带调试端口的实例、
> **不得**新建 profile 绕路。下面"必须隔离的场景"指的是**风险等级**，
> 处置方式是**报告并由机主决定**，不是让 AI 自己去起隔离实例。
> 隔离实例仅在机主明确要求时、由机主自己启动。

| 模式 | 启动方式 | 登录态 | 用途 |
|------|----------|--------|------|
| 真身（默认） | 不带 `--user-data-dir` | 真实账号 | 日常接管 |
| 隔离（deprecated） | `--user-data-dir=data/qqbrowser_instance` | 干净/旧 profile | 实验、演示、避免污染真身 |

### 怎么确认

```bash
curl http://localhost:9222/json/version
```

看 `webSocketDebuggerUrl` 里有没有 `qqbrowser_instance`：有 = 隔离，没有 = 真身。

### 必须隔离的场景

- 实验性 / 来源不明的 JS
- 可能触发风控的批量操作
- 需要干净 profile 的演示或测试
- 不想让操作出现在真实账号里

### 真身红线

- ❌ 不删 cookie、不退出登录
- ❌ 不批量关注/点赞/发送/改设置
- ❌ 不对未知页面执行写操作
- ✅ 操作前说明目的，操作后报告开了哪些 tab、是否已关闭

### 切换

1. 先关闭当前 QQBrowser 实例
2. 再带 `--user-data-dir=...` 启动
3. ❌ 不要让两个实例抢 9222

---

## 7. 交付规范

改完必须报告：

- 改了哪些文件
- 跑了哪些命令
- 结果原文（通过 / 失败）
- 未覆盖项单独列清单

❌ 不许说"应该可以"；失败就贴输出。

---

## 8. 常见错误清单

- ❌ 把脚本放到 `C:\Users\...\草稿`
- ❌ 在盘根建 `_tmp` / `chunks` / `probe`
- ❌ 复制 `cdp_send` 到新脚本
- ❌ 用 Python38 跑
- ❌ 把 cookie 明文贴进对话
- ❌ 对真身浏览器执行未知 JS
- ❌ 直接删 `output/` 里的敏感文件（先隔离、确认）
- ❌ 改完不跑测试就报"完成"

---

## 9. ★真身优先 · Tab 化使用★（2026-11-28 追加，机主明确偏好，最高优先）

> 来源：2026-11-28 微博采集任务。机主纠偏原话：
> 「不代表你要另外创，而是，你需要在真身正在用的时候，在真身利用 tab。」

### 核心偏好（必须照做）

**QQBrowser 真身在跑时，一切浏览器操作都在真身上以 tab 方式进行。**

```
✅ 正确姿势：真身（可能带 9222）→ open_tab → 干活 → close_tab
❌ 错误姿势：真身不顺手 → 另起 Chrome/Edge/QQBrowser 实例 → 新建独立 profile
```

- 登录态、cookie、扩展、日常环境**只在真身里**。绕开真身 = 丢掉一切，还要机主重新扫码。
- 「不杀真身」是保护，**不是**「不许用真身」。

### 完整禁止（不可用"另起实例"规避其中任何一条）

1. ❌ 杀真身进程 / 重启真身（会丢机主当前 tab——重启带端口是**机主**的动作）
2. ❌ 另起任何带 `--remote-debugging-port` 的浏览器实例（Chrome、Edge、QQBrowser 一律不许）
3. ❌ 新建独立 `--user-data-dir` / 临时 profile 绕路（包括"为了拿干净环境""为了不碰真身"）
4. ❌ 让第二个实例抢 9222
5. ❌ 用空 profile 新实例去要求机主扫码登录（除非机主明确要求）
6. ❌ 把「真身没带调试端口」当成另起实例的理由——正确处置见下

### 真身没带 9222 时怎么办（AI 的正确处置）

- **报告现状，等机主**：说明「真身当前没带 `--remote-debugging-port=9222`，
  需要机主重启真身带上端口（重启会关当前 tab，所以由机主决定时机）」。
- AI 不得在等待期间自行另起任何浏览器实例顶替。
- 真身带 9222 在跑时：一切操作 tab 化，只关自己开的 tab（§4.2 照旧）。

### 真身红线（照旧，全部有效）

- ❌ 不删 cookie、不退出登录
- ❌ 不批量关注/点赞/发送/改设置
- ❌ 不对未知页面执行写操作
- ✅ 操作前说明目的；操作后报告开了哪些 tab、是否已关闭
