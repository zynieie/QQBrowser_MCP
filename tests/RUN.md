# Browser MCP 一键验收手册

> 5 分钟内跑完验收、看到结果。详细验收项：`tests/VERIFICATION.md`。

---

## 0. 前置条件

### 0.1 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 0.2 启动 QQBrowser 并暴露 CDP 端口

> ⛔ **浏览器必须由机主自己启动**。AI 不得另起任何带调试端口的实例、不得新建 profile 绕路
> （根目录 `AGENTS.md` §9，最高优先）。真身没带 9222 时，AI 应报告并等待。

**方式 A：真身（默认）** —— 继承真实登录态，**AI 只走这条**：

```bash
"C:\Program Files\QQBrowser\QQBrowser.exe" --remote-debugging-port=9222 --remote-allow-origins=*
```

**方式 B：隔离实例（deprecated）** —— **仅在机主明确要求时由机主自己启动**：

```bash
"C:\Program Files\QQBrowser\QQBrowser.exe" --remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir=QQBrowser_MCP\data\qqbrowser_instance
```

**判断当前走哪条**：`curl http://localhost:9222/json/version`，`webSocketDebuggerUrl` 里含 `qqbrowser_instance` = 方式 B；不含 = 方式 A。

### 0.3 验证 CDP 端口可达

`curl http://localhost:9222/json/version` 返回 JSON 含 `webSocketDebuggerUrl` = 通过。

> 端口没开时（2026-12-05 当前就是这种状态）：
> `mcp_server.py --check` 退出码 1、E2E 打印 `[SKIP]` —— **都是预期行为**；
> MCP server 本体仍能启动，`initialize` / `tools/list` / `ping` 正常应答。

---

## 1. 单元测试（不依赖浏览器，先跑这个）

```bash
cd QQBrowser_MCP
python -m pytest tests/ -q
```

**预期（2026-12-05 实测）**：`34 passed`

- `test_cdp_protocol.py`：5 个（V-U01/U02/U03 + V-I01/I02）
- `test_cdp_helpers.py`：9 个（V-U04 五分支 + V-U05 三分支 + 位置护栏）
- `test_skill_coverage.py`：3 个（V-M01/M02 + V-G04 无重复）
- `test_account_switch.py`：17 个（账号快照工具：DPAPI 往返、密文无明文、只动作用域内 cookie、输出永不含 value）

不用 pytest 也可以：`python tests/_runner.py`（独立 runner，期望 PASS=34）。

**失败排查**：`ModuleNotFoundError: cdp_utils` → 从项目根目录跑；`No module named websocket` → `pip install -r requirements.txt`。

---

## 2. 元测试 — 能力覆盖矩阵

```bash
python -m pytest tests/test_skill_coverage.py::test_coverage_matrix -v -s
```

生成 `tests/coverage.json`（2026-12-05 实测 12 项 CDP 命令），例如：

```json
{
  "Storage.getCookies": ["demo_read_cookie.py", "mcp_server.py", "pan_login_helper.py"],
  "Network.setCookie": ["mcp_server.py"],
  "Target.createTarget": ["cdp_utils.py"]
}
```

扫一眼应注意到：`Storage.getCookies`/`Network.setCookie` 存在（V-G01/G02 已解决）；
`Input.dispatchMouseEvent` 不存在（V-G03 未解决）。

---

## 3. E2E 端到端（需要 QQBrowser 在 9222）

```bash
python tests/e2e_smoke.py      # 5 步 smoke（V-E01）
python tests/e2e_l1_demo.py    # L1 流程复现（V-E02）
```

smoke 流程：列 targets → 新开 tab → 跳 example.com → 截图 `output/e2e_smoke_proof.png` → 关 tab。

**通过条件**：退出码 0；截图存在且 > 5KB；打印 `[通过]`。
**端口不可达时**：打印 `[SKIP] CDP 不可达` 并退出码 0 —— SKIP 是预期行为，不是失败。

---

## 4. 验收判定

| 级别 | 达成条件 | 状态（2026-12-05） |
|------|----------|--------------------|
| L1 入门 | 单元 34 项 PASS + smoke/L1 截图正常 | ✅（2026-12-05 复跑，截图 > 5KB） |
| L2 中级 | `amap_step2_nanshan.png` 含"南山区"或 setCenter 被调用 | ⬜ E2E 未建（V-E03） |
| L3/L4 | `ox_alpha_info.json` 非空 / `ox_alpha_summary.json` 三字段非 None | ⬜ E2E 未建（V-E04/E05） |
| 完全掌握 | 上述全部 + V-G03 解决 | ⬜ 唯一缺口 V-G03 |

L2-L4 可先手动跑 `src/amap_nanshan.py` / `src/find_ox_alpha.py` / `src/fetch_ox_alpha.py` 验证。

> ⚠️ E2E 需要机主带端口启动浏览器；当前 9222 未监听，跑 E2E 会打印 `[SKIP]` 并退出码 0。

---

## 5. 常见问题排查

| 现象 | 原因 | 解法 |
|------|------|------|
| `ModuleNotFoundError: cdp_utils` | cwd 不对 / sys.path | 项目根目录再跑 |
| `ConnectionRefusedError: 9222` | 浏览器没带 debug port | **机主**按 0.2 重启（AI 不得另起实例） |
| `[SKIP] CDP 不可达` | 同上 | 同上（预期行为） |
| `mcp_server.py --check` 退出码 1 | 同上 | 同上（预期行为） |
| 工具调用返回 `isError: 无法连接 CDP…` | 同上 | 同上；server 本身仍可用（懒连接） |
| `ping` / `resources/list` 报 `-32601` | 旧版 server | 已于 2026-12-05 支持 |
| 截图 < 5KB | 页面没渲染完 | 调大脚本里的 `time.sleep` |
| `RuntimeError: CDP error ...` | CDP 命令参数错 | `GET /json` 看 target 结构，确认 `flatten=True` |
| `ValueError: I/O operation on closed file` | 旧版 cdp_utils import 时改写 stdout | 已于 2026-11-27 修复；复现则检查是否 import 了旧副本 |

---

## 6. 验收文件清单

```
tests\   RUN.md(本文件) · VERIFICATION.md(18项清单) · test_*.py(34项：5+9+3+17)
         e2e_smoke.py · e2e_l1_demo.py · zcode_smoke.py · zcode_attach_9444.py
         probe_bookmarks.py · probe_minimax_restored.py · test_account_switch.py
         coverage.json(生成物) · pytest_unit_output.txt(最近一次 pytest 留档)
src\     diag_3d_shot.py(本地 3D 诊断页截图) · 其余见 SKILL.md §10
网站快捷换号\  accswitch.py(CLI) · switcher.py · vault.py · README.md · accounts\(密文快照，gitignore)
output\  e2e_smoke_proof.png · e2e_l1_demo_proof.png
```

> ⚠️ `output/_sensitive_quarantine_20261127/` 含明文 cookie / 登录二维码截图，勿外传、勿提交（见根目录 `.gitignore`）。
