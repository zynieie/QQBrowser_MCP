# Browser MCP 验收清单

> **所有验收项 pass = 掌握这个 Browser MCP**。
> 验收对象：`QQBrowser_MCP\`（AI 接管 QQBrowser 的纯 CDP 工具集）
> 验收基准：`README.md` 声明的能力 × 代码实际实现 × `output/*.png|json` 真实产物
> 命令手册：`tests/RUN.md`；单元测试本身就是各项的可执行断言。

---

## 2026-12-20 复核结论

- 公开仓库收敛：移除预生成的分析产物与写死的测试字面量（改为测试运行时即时生成 / 打印）
- `src/`、`tests/`、`docs/` 改为白名单收录：未列出的本机脚本与产物默认不入库
- 单元测试 **34/34 PASS**（pytest 与 `tests/_runner.py` 双路径，2026-12-20 复跑）

---

## 2026-12-05 复核结论

- 单元测试 **34/34 PASS**（pytest 与 `tests/_runner.py` 双路径）
- E2E **V-E01 + V-E02 PASS**（example.com，2026-12-05 复跑，截图均 > 5KB 阈值）
- V-G01 / V-G02 / V-G04 **已解决**；**V-G03 是唯一剩余缺口**
- 本轮（11-27）修复：`cdp_utils` import 副作用导致 pytest 崩溃；脚本重复 `cdp_send`；
  MCP 响应缺 `result` 包装；`read_cookies` 不必要的 page session
- 本轮（12-05）修复：补 `ping` / `resources/list` / `prompts/list`；工具 schema 补默认值；
  CDP 连接失败改为可操作提示；诊断类脚本合规化（关 tab / `OUTDIR` / 去 import 副作用；该脚本未随公开仓库分发）
- ⚠️ 当前 9222 未监听（浏览器未带端口运行）→ `--check` 退出码 1、E2E `[SKIP]`，均为预期

---

## 验收总览（18 项 = 14 可执行 + 4 缺口标注）

| 编号 | 验收项 | 状态 | 断言位置 / 关键产物 |
|------|--------|------|---------------------|
| V-U01 | `cdp_send()` id 递增 + sessionId 透传 | ✅ | `test_cdp_protocol.py` |
| V-U02 | `cdp_send()` error → RuntimeError（消息含 `CDP error`） | ✅ | 同上 |
| V-U03 | `cdp_send()` params=None 不带 params 字段 | ✅ | 同上 |
| V-U04 | `evaluate()` 分支：value / undefined / description / 兜底 str / exceptionDetails | ✅ | `test_cdp_helpers.py` |
| V-U05 | `wait_for_text()`：命中→True / 超时→False / 异常不传播 | ✅ | 同上 |
| V-M01 | 能力覆盖矩阵即时扫描（≥7 项；实测约 11 项，仅打印不落盘） | ✅ | `test_skill_coverage.py` → stdout |
| V-M02 | README 6 项承诺全落地；`Input.dispatchMouseEvent` 不得出现 | ✅ | 同上 |
| V-I01 | `CDP()` 从 `/json/version` 取 URL 并连接 | ✅ | `test_cdp_protocol.py` |
| V-I02 | 过滤 id 不匹配的响应 | ✅ | 同上 |
| V-E01 | smoke：开 tab → example.com → 截图 → 关闭 | ✅ 2026-12-05 | `output/e2e_smoke_proof.png`（> 5KB） |
| V-E02 | L1 流程复现（title 含 Example） | ✅ 2026-12-05 | `output/e2e_l1_demo_proof.png`（> 5KB） |
| V-E03 | L2：JS 注入模拟搜索 + 强制定位 | ⬜ 未建 | 演示脚本未随公开仓库分发 |
| V-E04 | L3：文本提取 + 滚动 | ⬜ 未建 | 同上 |
| V-E05 | L4：轮询 + 字段提取 | ⬜ 未建 | 同上 |

> **附加测试**（不在 V-U 编号内）：`tests/test_account_switch.py` **17 项** —— 账号快照工具
> `网站快捷换号/`（DPAPI 往返、密文无明文、label 防穿越、只动作用域内 cookie、
> 输出永不含 value、先写后删）。2026-12-05 另做真实浏览器端到端自测
> （`example.com` 假 cookie：快照 → dry-run → apply → verify 一致，其余 554 条登录态未动）。
> **单元测试合计 34 项**。

---

## 缺口标注（V-G）

### V-G01 — 读 cookie ✅（2026-09-29）

- 实现：`Storage.getCookies`（browser-level，免 attach）；位置 `demo_read_cookie.py` + `mcp_server.read_cookies/get_cookie`
- 实测：2026-09-29 335 条/92 域名；2026-11-27 复核 444+ 条（随浏览器状态变化）
- 安全策略：`read_cookies` 只出元数据，`get_cookie` 才取单条明文

### V-G02 — 写 cookie ✅（2026-09-29）

- 实现：`Network.setCookie`，位置 `mcp_server.set_cookie`（attach → set → detach）

### V-G03 — 真实鼠标点击 ❌ 唯一剩余缺口

- 现状：全部用 `Runtime.evaluate` 派发 DOM 事件，对 React/Vue SPA 不可靠
- 建议：Playwright ≥1.50 `connect_over_cdp`，或 CDP `Input.dispatchMouseEvent`
- 验收方式：元测试 stdout 的覆盖矩阵出现 `Input.dispatchMouseEvent` 且 V-M02 不报错，同步更新文档

### V-G04 — `cdp_send()` 唯一化 ✅（2026-11-27）

- 历史：6 个脚本各复制一份，且 import 时改写 `sys.stdout` 导致 pytest 崩溃
- 现状：唯一实现 `src/cdp_utils.py`；`test_no_cdp_send_duplication` 扫描 `src/ + tests/ + mcp_server.py`

---

## 难度分级与掌握标准

| 难度 | 验收项 | 跑通 = 掌握 |
|------|--------|-------------|
| L0 单元 | V-U/V-M/V-I 共 9 项 | CDP 协议 + 工具封装 |
| L1 入门 | V-E01 + V-E02 | 开 tab + 跳 URL + 截图 |
| L2 中级 | V-E03 | JS 注入模拟交互 |
| L3/L4 | V-E04 / V-E05 | 文本提取滚动 / 轮询结构化提取 |
| 缺口 | V-G01..04 | 明确知道还差什么 |

**入门** = L0 9 项 + L1（已达成）；**完全掌握** = 补齐 V-E03..05 + V-G03。

### 5 分钟验收路径

1. `python -m pytest tests/ -v`（1 分钟）
2. **机主**启动 QQBrowser（带 `--remote-debugging-port=9222 --remote-allow-origins=*`）
3. `python tests/e2e_smoke.py`
4. 看 `output/e2e_smoke_proof.png` 是 example.com = 入门通过

---

## 待办

- [x] V-G01/G02/G04 + `requirements.txt` + pytest 崩溃修复（2026-11-27/28）
- [x] 协议补全 `ping`/`resources/list`/`prompts/list` + schema 默认值（2026-12-05）
- [ ] 补 L2 / L3 / L4 三个场景的 E2E（V-E03..05）
- [ ] 评估 Playwright / `Input.dispatchMouseEvent`（V-G03）
- [ ] （可选）把元测试的覆盖矩阵输出接到 README 能力清单
