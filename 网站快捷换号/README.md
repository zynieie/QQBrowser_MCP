# 网站快捷换号

> 把"当前浏览器里某站点的登录态"存成**加密快照**，换号时写回去，
> 省掉每次重新扫码 / 输密码 / 过人机验证。
> 只操作**你自己浏览器里已经存在的会话**，不破解任何验证，也不凭空造登录态。

---

## 1. 它能做什么 / 不能做什么

| ✅ 能 | ❌ 不能 |
|---|---|
| 把某站点当前登录态存成快照（DPAPI 加密） | 从零创建登录态（你得先在浏览器里登录过一次） |
| 一条命令在多个已存快照之间切换 | 绕过验证码 / 人机验证（站点重新挑战时仍需人工过一次） |
| 只动目标站点的 cookie，其余登录态一条不碰 | 保证快照永久有效（服务端过期/轮换后需重新快照） |
| 切换前自动备份，可随时切回 | 跨机器使用（密文绑定当前 Windows 用户 + 本机） |

---

## 2. 前置条件

1. **QQBrowser 真身带调试端口在跑**（由机主启动，AI 不得另起实例 —— 见 `../AGENTS.md` §9）
   ```
   C:\Program Files\QQBrowser\QQBrowser.exe --remote-debugging-port=9222 --remote-allow-origins=*
   ```
2. 解释器固定：`python`
3. 依赖：`websocket-client`（CDP）+ `pywin32`（DPAPI 加密）。缺 pywin32 时工具会**拒绝保存**，不会退化成明文。

---

## 3. 五分钟上手

```bash
cd QQBrowser_MCP\网站快捷换号

# 下文 <PY> 代表 python（每次都写全路径即可）

# ① 此刻浏览器里是账号 A —— 存下来
<PY> accswitch.py snapshot A_主号 --domain bilibili.com --note "主号"

# ② 退出、登录账号 B（这一步需要你手动过一次验证）—— 再存
<PY> accswitch.py snapshot B_小号 --domain bilibili.com --note "小号"

# ③ 以后换号：先 dry-run 看会动什么
<PY> accswitch.py switch A_主号

# ④ 确认无误再真正写入（自动备份切换前状态）
<PY> accswitch.py switch A_主号 --apply --reload

# ⑤ 校验
<PY> accswitch.py verify A_主号
```

> **关键**：每个账号都必须**在浏览器里真实登录过一次**才能做快照。
> 工具省掉的是"之后每次切换"的重复登录，不是"第一次登录"。

---

## 4. 命令手册

| 命令 | 作用 | 是否写浏览器 |
|---|---|---|
| `list` | 列出所有快照（作用域 / 条数 / 备注） | 否 |
| `snapshot <label> --domain <根域>` | 保存当前登录态 | 否（只读 cookie → 加密落盘） |
| `switch <label>` | **dry-run**：只打印计划 | 否 |
| `switch <label> --apply` | 写入快照 + 过期删除作用域内多余 cookie | **是** |
| `switch <label> --apply --reload` | 同上，并 reload 同域 tab | 是 |
| `verify <label>` | 对比当前与快照（只比名字，不看值） | 否 |
| `remove <label>` | 删除快照文件 | 否（删文件） |

**参数**：

- `--domain` 可重复：`--domain baidu.com --domain baidupcs.com`
- `--note`：备注；`--force`：作用域命中 >300 条时仍保存（防 `--domain com` 这种误写）
- `--no-backup`：跳过切换前自动备份（不建议）
- `--verbose`：列出全部将写入/删除的 cookie（仍然不含值）

---

## 5. 切换时到底动了什么

```
读取全浏览器 cookie（仅内存，不落盘、不打印）
  ├─ 作用域内 & 在快照里      → Storage.setCookies 写入
  ├─ 作用域内 & 不在快照里    → 过期覆盖（等效删除，只影响这一条）
  └─ 作用域外（其余所有站点） → 完全不碰
```

- 作用域 = 根域及其子域（`bilibili.com` 命中 `.bilibili.com`、`www.bilibili.com`）
- 绝不使用 `Storage.clearCookies` / `clearDataForOrigin`（那会清掉整个上下文）
- 先写后删，避免中间态被站点判定为已登出
- 自动备份名：`_backup_<label>_<时间戳>`，切回去就是 `switch <备份名> --apply`

---

## 6. 安全设计

| 风险 | 处置 |
|---|---|
| 明文落盘 | 不存在。落盘只有 DPAPI 密文（`accounts/<label>.dpapi`），绑定当前用户 + 本机 |
| 明文进对话/日志 | 所有输出只含 `name@domain/path len=N`，**永不输出 value**（有单测断言） |
| 误删其它站点登录态 | 只动作用域内 cookie；`plan.stats.untouched` 会告诉你多少条没碰 |
| 误操作 | `switch` 默认 dry-run，必须显式 `--apply`；写前自动备份 |
| `--domain` 写太宽 | 命中 >300 条直接拒绝，需 `--force` |
| 快照文件外泄 | `.gitignore` 已忽略 `accounts/`；密文换机器/换用户也解不开。**仍不要外传** |
| label 路径穿越 | `vault.safe_label` 清洗，文件只能落在 `accounts/` 内（有单测） |

---

## 7. 已知限制（请如实看待）

1. **服务端会话会过期/轮换**：很多站点会刷新 token。快照是"某一时刻"的，长期不用可能失效 → 重新登录一次再 `snapshot` 覆盖。
2. **设备/风控绑定**：部分站点把会话和设备指纹、IP 绑定。换号后可能仍触发安全验证 —— 这是站点的风控，工具不绕过。
3. **httpOnly cookie 可以存取**：走的是 CDP `Storage.getCookies`（浏览器层），不受 `document.cookie` 限制。
4. **会话 cookie（关闭浏览器即失效）**：快照里不带 `expires`，写回后仍是会话 cookie。
5. **页面不会自动刷新**：写回后需 `--reload` 或手动刷新才生效。
6. **只支持当前这一个浏览器 profile**：不跨浏览器、不跨机器。

---

## 8. 文件说明

```
网站快捷换号\
├── accswitch.py    # CLI 入口（list / snapshot / switch / verify / remove）
├── switcher.py     # 纯逻辑：作用域、身份键、计划、写入（可单测）
├── vault.py        # DPAPI 加密存储（accounts/*.dpapi）
├── README.md       # 本文件
└── accounts\       # 快照目录（gitignore，敏感）
```

- 协议层复用 `../src/cdp_utils.py`，**没有复制任何 CDP 代码**（符合 `../AGENTS.md` §3.1）
- 单元测试：`../tests/test_account_switch.py`（17 项，含"输出绝不含明文""只动作用域内 cookie"断言）

---

## 9. 验证记录

- 单元测试 17/17 PASS（本工具；项目合计 34 项，2026-12-05）
- 真实浏览器端到端自测（2026-12-05，`example.com` 假 cookie）：
  快照 A/B → dry-run → `--apply` 切 A → verify 一致 → 切 B → verify 一致，
  "完全不碰: 554" 条其它登录态；自测 cookie 与快照已全部清理。

## 10. 出问题时

| 现象 | 处置 |
|---|---|
| `无法连接 CDP` | 浏览器没带 9222 → 请机主重启带上端口（AI 不要另起实例） |
| `拒绝保存：缺少 win32crypt` | `pip install pywin32`（装进 Python 3.8 环境） |
| `解密失败` | 快照不是当前用户/本机加密的 → 删除后重新 `snapshot` |
| 切完仍是原账号 | 加 `--reload` 或手动刷新；仍不行则快照已过期，重新登录 + `snapshot` |
| 切错了 | `list` 找 `_backup_...`，`switch <备份名> --apply --reload` |
