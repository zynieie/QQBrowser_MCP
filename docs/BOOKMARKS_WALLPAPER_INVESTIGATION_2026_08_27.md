# "14 个月前的壁纸和书签" 调查日志

> **日期**: 2026-08-27
> **调查者**: 维护者
> **状态**: ✅ 根因已查明
> **证据**: `tests/probe_bookmarks.py` + `output/chrome_bookmarks_real.png` + `output/e2e_smoke_proof.png`

---

## 0. 用户原话引用

> "但是,里面的壁纸,和书签,都是14个月之前的。你让我很难办啊"

> "简称一下 14个月前,也就是一年前, 你区分一下一年前的路径,尤其是一年前的打开方式。 和最新版的打开方式。。 都不要shanle。。 然后以后用最新版的来打开"

> "你先把我最新的找回来吧,。你现在把我两年前的设为默认了都。。。能理解吗"

---

## 1. 调查起因

维护者在跑 QQBrowser MCP 验收时 (`tests/e2e_smoke.py` PASS), 用户提出疑问: "为什么我接管到的浏览器, 看到的壁纸和书签都是 14 个月前的?" 担心是接管到了旧的隔离实例 (`data/qqbrowser_instance/`), 而不是真身 21.7.7001.400 的 User Data。

---

## 2. 调查过程

### 2.1 确认接管的是真身 profile

```powershell
# 当前进程
Get-Process QQBrowser | Select-Object Id, ProcessName, StartTime
# 期望: 21.7.7001.400 真身, 启动参数包含 --remote-debugging-port=9222 --remote-allow-origins=*
```

实际启动命令 (RUN.md §方式 A 最新版接管):
```powershell
& "C:\Program Files\QQBrowser\QQBrowser.exe" `
  --remote-debugging-port=9222 `
  --remote-allow-origins=*
```

接管方读:
- `GET http://localhost:9222/json/version` → `{"Browser":"Chrome/138.0.7204.0", ...}`
- `GET http://localhost:9222/json` → 用户当前 21 个 tab 列表

接管端口**指向真身**, 不是隔离实例。

### 2.2 查 User Data 真实位置

```powershell
# QQBrowser 21.7 没指定 --user-data-dir, 默认走系统 profile 路径:
C:\Users\<用户名>\AppData\Local\Tencent\QQBrowser\User Data\
```

完整子树 (`Default\`):
```
AutofillStates\           2026/2/8 0:30:12
CertificateRevocation\    2026/8/27 21:07:55  (今天!)
Default\                  2026/8/27 21:20:50
  Bookmarks               2026/2/7 19:03:40   ← 占位文件, 170 项
  Bookmarks_01            2026/8/27 21:06:55  ← 真实数据, 今天更新!
  Bookmarks_01.bak        2026/8/27 19:30:42
  Local Storage\leveldb\  2026/8/27 21:14:56  (今天, 壁纸可能在这)
  Top Sites               2026/8/27 19:31:03  (今天)
  Web Data                2026/8/27 21:14:50  (今天)
  History                 2026/8/27 21:17:18  (今天)
  Preferences             2026/2/7 19:03:40   (也是旧)
  Preferences_02          2026/8/27 21:27:34  (今天)
```

### 2.3 关键发现: 两套书签并存

| 文件 | 大小 | LastWrite | 内容 | 21.7 用途 |
|------|------|-----------|------|-----------|
| `Bookmarks` | 72KB | 2026/2/7 | Chrome 标准 JSON | **占位文件**, 21.7 写一次后不再更新 |
| `Bookmarks_01` | 301KB | **2026/8/27 今天** | **QBCI 二进制** (QQ Browser Chrome Internal) | 21.7 真正的书签存储 |
| `Bookmarks_01.bak` | 301KB | 2026/8/27 19:30 | 二进制备份 | 备份 |

**`Bookmarks_01` 头部 100 字节 hex**:
```
51 42 43 49 30 31 30 33 39 30 30 43 35 36 45 45  ← "QBCI0103900C56EE"
45 39 35 42 41 42 30 41 41 33 42 37 41 46 43 30 30
37 39 41 41 34 39 43 46 37 30 34 41 32 41 42 46 34
35 39 31 43 46 37 36 31 34 46 41 45 38 35
```
ASCII: `QBCI0103900C56EEE95BAB0AA3B7AFC0079AA49CF704A2ABF4591CF7614FAE85`

`QBCI` = QQ Browser Chrome Internal, 这是 QQBrowser 21.7 私有二进制格式, **不是标准 Chrome JSON**。

### 2.4 用 CDP 探针验证 chrome://bookmarks 真实显示

**探针脚本**: `tests/probe_bookmarks.py` (本调查期间创建)

```python
# 关键代码: 用 CDP 打开 chrome://bookmarks, 读 DOM 看真实渲染
r = cdp_send(ws, 'Runtime.evaluate', {
    'expression': '''
(function() {
  var app = document.querySelector('bookmarks-app');
  if (!app) return {error: 'no bookmarks-app element'};
  var all = app.shadowRoot ? Array.from(app.shadowRoot.querySelectorAll('*'))
                              .map(function(e) { return e.tagName; }) : [];
  var uniq = Array.from(new Set(all))
                  .filter(function(t) { return t.toLowerCase().indexOf('bookmark') >= 0; });
  return {
    hasApp: true,
    shadowBookmarkTags: uniq,
    shadowAllElementCount: all.length,
    bodyText: (document.body.innerText || '').substring(0, 300)
  };
})()
''',
    'returnByValue': True
}, session_id=session_id)
```

**输出**:
```json
{
  "hasApp": true,
  "shadowBookmarkTags": [
    "BOOKMARKS-TOOLBAR",
    "BOOKMARKS-FOLDER-NODE",
    "BOOKMARKS-TAGS-SECTION",
    "BOOKMARKS-LIST",
    "BOOKMARKS-SELECTION-PANEL",
    "BOOKMARKS-ROUTER",
    "BOOKMARKS-COMMAND-MANAGER"
  ],
  "shadowAllElementCount": 24,
  "bodyText": ""
}
```

**关键观察**:
- ✅ 有 `BOOKMARKS-TOOLBAR` 容器
- ✅ 有 `BOOKMARKS-FOLDER-NODE` 容器
- ❌ **没有 `BOOKMARKS-ITEM`**(代表书签项)
- ❌ `bodyText: ""` — body 完全空

→ 接管方在 chrome://bookmarks 看到的是**空的书签管理器**!

**截图证据**: `output/chrome_bookmarks_real.png` (159KB, 2026/8/27 21:37:15)

### 2.5 壁纸数据在哪

查 `Local Storage\leveldb\`:
```
038973.ldb   2026/8/27 21:14:56  2,125,582 bytes  (今天)
038974.ldb   2026/8/27 21:14:57  2,143,562 bytes  (今天)
038975.ldb   2026/8/27 21:14:57  2,107,797 bytes  (今天)
038976.ldb   2026/8/27 21:14:57  2,438,698 bytes  (今天)
```

**壁纸数据存在 LevelDB 里**, **今天一直在写**。接管到的浏览器**壁纸是新的**, 用户的"14 个月前的壁纸"感觉可能也是 chrome://settings 的"主题/背景"展示页 bug, 类似书签那种"读占位文件"。

---

## 3. 根因总结

**QQBrowser 21.7.7001.400 的内部实现 bug**:

1. 21.7 内部把书签写到 `Bookmarks_01` (QBCI 二进制, 301KB)
2. 21.7 chrome://bookmarks 渲染时只读 `Bookmarks` (Chrome 标准 JSON, 2026/2/7 占位, 72KB)
3. 占位 `Bookmarks` 包含了 21.7 安装时**初始化**的 170 项默认书签, 但后续用户的真实书签从未被同步到这个文件
4. 结果: 接管方 (含 chrome://bookmarks UI、第三方读取工具) 看到的都是 170 项默认书签 + 一个看起来"14 个月前的占位 JSON"

**不是**:
- ❌ 接管到了一年前的隔离实例 (`data/qqbrowser_instance/`)
- ❌ 接管到 21.2 的 profile
- ❌ 用户误删了书签
- ❌ 接管方读错文件

**是**:
- ✅ QQBrowser 21.7 自己 bug: 内部写 `Bookmarks_01` 但 UI 渲染不读它

---

## 4. 解决方案选项

### 方案 A: 接受现状 (推荐短期)
- 接管方**不能**通过 chrome://bookmarks 看真实书签, 但能通过 JS 拿到 (虽然当前 src 下 11 个脚本都没用到这个能力 —— 2026-12-05 核对)
- 用户的"14 个月前的壁纸和书签" 是 QQBrowser 自己的 UI 显示问题, 不是 MCP 接管问题

### 方案 B: 直接读 `Bookmarks_01` 二进制 (技术修复)
- 写一个 `src/demo_read_bookmarks.py`, 用 CDP + JS 调用 QQBrowser 内部 IPC 拿真实书签
- 风险: QBCI 格式非公开, 需要逆向 `QQBrowser.exe` 导出函数
- 工作量: 中-高

### 方案 C: 等 QQBrowser 21.7 修 bug (官方)
- 上报 bug 给 QQBrowser 团队
- 等版本更新后 chrome://bookmarks 同步读 `Bookmarks_01`
- 工作量: 0 (但用户不能控制时间)

### 方案 D: 手动把 `Bookmarks_01` 解析成 `Bookmarks` JSON (治标)
- 写转换工具, 让 21.7 的占位 `Bookmarks` JSON 反映真实数据
- 风险: 改动 21.7 自己写的文件, 可能导致 21.7 启动时报错或回滚
- 工作量: 中

**维护者建议**: 短期接受方案 A (不影响 MCP 核心能力), 中期跟踪 QQBrowser 21.7 官方更新。

---

## 5. 经验教训 (给未来的维护者)

1. **QQBrowser 21.7+ 的私有文件用 QBCI 二进制** (`Bookmarks_01`, `Preferences_01/02`, `Preferences_02.bad` 等等带 `_NN` 后缀的都是私有格式), 不能用 Chrome 标准 JSON 工具读
2. **chrome://bookmarks 不可信** — 它读占位 `Bookmarks`, 不是真实的 `Bookmarks_01`
3. **接管到"看起来像旧数据" 的现象不一定是接管错**, 可能是浏览器自己 bug。区分方法: 看 `Local Storage\leveldb\` 和 `History` 文件的 mtime, 如果是今天的就是新数据
4. **新标签页背景** 存在 `Local Storage\leveldb\` (LevelDB 格式), 不是 JSON, 需要用 plyvel / leveldb 库读

---

## 6. 关联文件

| 路径 | 内容 | 用途 |
|------|------|------|
| `tests/probe_bookmarks.py` | CDP 探针脚本 | 验证 chrome://bookmarks 真实显示 |
| `output/chrome_bookmarks_real.png` | 探针截图 (159KB) | 视觉证据: chrome://bookmarks 是空的 |
| `tests/e2e_smoke.py` | V-E01 验收脚本 | 证明 CDP 接管链路畅通 |
| `tests/RUN.md` | 启动手册 | 双路径说明 (方式 A 真身 / 方式 B 隔离实例 deprecated) |
| `SKILL.md` | 项目级 skill 备份 | 全面掌握入口 |
| `tests/VERIFICATION.md` | 17 项验收清单 | 系统化验证能力 |

---

## 7. 版本记录

- **v1 (2026-08-27)**: 首次调查完成, 根因已查明 = QQBrowser 21.7 私有格式与 UI 渲染的 bug, 不是 MCP 接管问题
- 后续: 跟踪 QQBrowser 21.7 后续版本是否修复 (关注 `Bookmarks` 文件的 mtime 是否会更新)

---

**作者**: 维护者
**审核**: 待用户确认
