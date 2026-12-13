# QQBrowser MCP 已探索领域 (避免重复造轮子)

> **日期**: 2026-08-29
> **目的**: 标记已探索过的 QQBrowser 内部机制,避免维护者重复造轮子
> **维护人**: 维护者 (每次新发现就更新这里)

---

## ✅ 已探索 (不要再碰,直接读这里)

### 1. UBAQuickLinks JSON 文件结构
- **位置**: `User Data\Default\UBAQuickLinks` + `User Data\Default\1aa0f98249aa6cd7\UBAQuickLinks` (老 profile 迁移残留)
- **结构**: `{data: [{title, type, icon, extra, children: [{title, url, uuid, last_modified, icon, type, extra}], ...}], version, merged, unsync}`
- **写入历史**: 7/7 (21.2 时代), 8/26 (21.7 重置成 10 个 QQ 官方默认)
- **关键事实**: **21.7 UI 不读这个 JSON 文件**! chrome.dll 的 `AioFastLinkDataManager::LoadFastLinkDatas` 启动时读一次,然后 UI 只读 native DB
- **不要做**: 修改 JSON 文件后重启浏览器,期望 UI 显示 — **完全无效**!

### 2. chrome.qbQuickLinkEx API (核心!)
- **路径**: 27 个 qb 前缀 API 之一,在 chrome.dll 里实现 (`uba::jsapi::QbQuickLinkEx*Function` 系列)
- **调用 context**: 必须 `chrome-extension://njpimkafhijeajnkikibmjfpmehinibe/page/index.html` 或 `_generated_background_page.html` (扩展 origin, 不是普通 page context)
- **可用方法**:
 - `chrome.qbQuickLinkEx.getFolders(include_deleted, callback)` → folders: `[{id, title, type, ...}]`
 - `chrome.qbQuickLinkEx.getQuickLinksByFolderId({parent_id, filter}, callback)` → links: `[{id, title, url, type, icon, extra}]`
 - `chrome.qbQuickLinkEx.create({parent_id, dest_id, type, title, url, icon, extra}, callback)`
 - `chrome.qbQuickLinkEx.remove({id}, callback)`
 - `chrome.qbQuickEx.update(...)`
 - `chrome.qbQuickLinkEx.move({id, parent_id, dest_id}, callback)`
- **folder id 格式**: `9223372036854775806` (int64 max - N 模式, 大数 ID)
- **link id 格式**: 同样 int64 大数, create 时 dest_id 会被 chrome.dll 重新分配,不要假设能控制 id

### 3. 21.7 chrome.dll 反编译产物 (只读)
- **位置**: `QQBrowser_MCP\decompile\readonly_20260829\` (全部文件已设只读)
- **文件**:
 - `background.js` (2,797 B) — 扩展 background, 只响应 checkReady
 - `pre-theme.js` (229 B) — 主题检测
 - `index-209e1105.js` (626 KB) — 天气/新闻/股票 site card 逻辑, **无 QuickLink 字面量**
 - `index-f8ca546b.js` (356 KB) — **QuickLink + 新标签页主逻辑, 134 个 QuickLink 命中, 全是 qbQuickLinkEx.* 调用**
 - `chrome_21_7_strings.txt` (4.9 MB) — chrome.dll 所有 unique strings
- **报告**: `REPORT_chrome_qbQuickLinkEx_discovered.md` (同目录)

### 4. 21.7 chrome.dll strings 关键发现
- **新引入字符串** (vs 21.2):
 - `BUG_TOGGLE_158911788_FIX_AIO_FASTLINK_DRAG_CRASH`
 - `BUG_TOGGLE_160173135_QUICKLINK_DRAG_SORT_FIX`
 - `FEATURE_TOGGLE_133501862_FASTLINK_DELETE_USE_UBA_IMAGE_TEXT_DIALOG`
 - `[QuickLink] QuickLinkNodeAdded dropped, corrected_index=` ← **关键! 21.7 可能"默默丢弃"非法条目**
 - `ubabookmark` ← 新 schema 类型
- **现有字符串**: `UBAQuickLinks`, `UBAQuickLinkIcons`, `aio_dock_fastlink_view.cc`, `aio_fastlink_data_manager.cc`, `QbQuickLinkExGetFoldersFunction` 等

### 5. 21.7 vs 21.2 DLL 差异
- **DLL 列表相同** (26 个), 但 **chrome.dll 大小差异 1.6 MB** (21.7 = 279MB, 21.2 = 277MB)
- 功能改动只在 chrome.dll
- 21.7 exe 跟 21.7.7001.400\QQBrowser.exe 是同一份 (顶层 launcher)

### 6. 新标签页扩展版本
- **真身 21.7**: `njpimkafhijeajnkikibmjfpmehinibe\2.16.0_0\` (v2.16.0)
- **隔离实例 21.2**: 旧版 v2.11.2 (已删)
- **manifest key** (扩展公钥) 相同 → 同一个扩展身份,不是不同扩展

### 7. chrome://newtab 渲染
- **body.innerText** 可读: 真身含 "直达快链 / 生活娱乐 / 工作学习 / 购物出行" 4 个文件夹 + 各 folder 内容
- **shadow DOM BFS** 抓不到链接 — 21.7 用 closed shadow root 或 iframe, 抓不到 `<a>` 标签
- **截图证据**: `output/minimax_API_FIXED.png` (部分), `output/minimax_API_FIXED_FULL.png` (完整 1280x2000)

### 8. chrome.topSites.get / chrome.history.search
- **page context 调用都返回空** `{}` (限制权限)
- 需要在扩展 context 或 background page 才能拿到真实数据
- **不要重复试**, 已知无权限

### 9. chrome://bookmarks UI 显示空
- **根因** (2026-08-27 调查): 21.7 chrome://bookmarks UI 读 `Bookmarks` (Chrome 标准 JSON, 占位), 不读 `Bookmarks_01` (QBCI 二进制, 真实数据)
- **详见**: `docs/BOOKMARKS_WALLPAPER_INVESTIGATION_2026_08_27.md`

---

## ❓ 未探索 / 待用户指示

### A. chrome.bookmarks API
- **未试过** `chrome.bookmarks.getTree()` / `getChildren('1')` 在扩展 context
- 用户"上方书签的快捷键" / "bilibili 之类的快捷键" 可能是 chrome.bookmarks Bookmarks bar
- **待用户确认**: "上方书签快捷键"具体指 chrome Bookmarks bar? 还是 QQBrowser 自定义的 Quick Link?
- **猜测**: 用户说的"上方书签" = chrome 标准 Bookmarks bar (地址栏下面那条) — 这条通常包含 bilibili / minimax / grok 等用户手动加的书签快捷方式

### B. 21.7 native DB 路径
- **未找到**: chrome.dll 用什么 SQLite / LevelDB 存 quick link? 路径在哪?
- **strings 提示**: `QBAioFastLinkDatas`, `LoadFastLinkDatas`, 但具体文件路径 strings 没暴露
- **需要**: Ghidra 反汇编 `AioFastLinkDataManager::LoadFastLinkDatas` 才能找到

### C. 用户"原始版本"的真实状态
- **用户说**: "我最初的版本如何它就是那个版本"
- **不是** chrome.qbQuickLinkEx.create 硬塞 (我刚才犯的错误)
- **可能是**: QQBrowser 升级前的某个 native DB 备份, 或 QQ 账号 sync 后的状态
- **待用户**: 告诉我"原始版本"在哪里, 我不应该自己猜

### D. chrome://bookmarks 真实书签能否通过 CDP 抓
- 已知 chrome://bookmarks UI 读 Bookmarks (占位), 不读 Bookmarks_01 (QBCI)
- **未试过**: 直接读 Bookmarks_01 QBCI 二进制解析
- **未试过**: chrome.bookmarks.getTree() API (扩展 context)

---

## 🚫 已证明错误的方向 (不要重做)

1. ❌ **修改 UBAQuickLinks JSON 文件期望 UI 显示** — 21.7 不读这个文件
2. ❌ **启动 21.2 隔离实例对比测试** — 用户说"测试集思路", 不要
3. ❌ **靠"截图就以为恢复成功"** — 我之前截了 10 个 QQ官方默认图标就以为"恢复", 用户说错了
4. ❌ **chrome.qbQuickLinkEx.create 硬塞 minimax 当作"原始版本"** — 用户刚才说: "不是你把它加进去它就在"
5. ❌ **shadow DOM BFS 抓 chrome://newtab** — 21.7 用了 closed shadow root, 抓不到

---

## 🔧 已工作 CDP 调用模板 (不要重新发明)

### 接管 + 新 tab + navigate
```python
ws = websocket.create_connection(ver['webSocketDebuggerUrl'], timeout=30)
r = cdp_send(ws, 'Target.createTarget', {'url': 'about:blank'})
target_id = r['targetId']
r = cdp_send(ws, 'Target.attachToTarget', {'targetId': target_id, 'flatten': True})
session_id = r['sessionId']
cdp_send(ws, 'Page.enable', session_id=session_id)
cdp_send(ws, 'Page.navigate', {'url': 'chrome-extension://njpimkafhijeajnkikibmjfpmehinibe/page/index.html'}, session_id=session_id)
time.sleep(8)
```

### chrome.qbQuickLinkEx.getFolders + getQuickLinksByFolderId
```python
folder_js = r'''(async()=>{
  var f = await new Promise(r => chrome.qbQuickLinkEx.getFolders(false, f => r(f)));
  var t = f.find(x => x.title === "\u76f4\u8fbe\u5feb\u94fe");
  return t ? {id: t.id} : null;
})()'''
# 用 awaitPromise: True, returnByValue: True
```

### chrome.qbQuickLinkEx.create
```python
create_js = r'''(async()=>{
  return await new Promise(r => {
    chrome.qbQuickLinkEx.create({
      parent_id: "''' + folder_id + r'''",
      dest_id: "''' + new_id + r'''",
      type: "site", title: "...", url: "...",
      icon: "", extra: '{"size":{"length":1,"height":1}}'
    }, function(result){ r({ok:true, result:result}); });
  });
})()'''
```

### 截图
```python
cdp_send(ws, 'Page.captureScreenshot', {'format': 'png'}, session_id=session_id)
img = base64.b64decode(r['data'])
open(out_png, 'wb').write(img)
```

### 大 viewport 截图
```python
cdp_send(ws, 'Emulation.setDeviceMetricsOverride', {'width':1280,'height':2000,'deviceScaleFactor':1,'mobile':False}, session_id=session_id)
```

---

## 📚 关联文件

- `docs/BOOKMARKS_WALLPAPER_INVESTIGATION_2026_08_27.md` — 14 个月前的书签调查
- `decompile/readonly_20260829/REPORT_chrome_qbQuickLinkEx_discovered.md` — 反编译报告
- `decompile/readonly_20260829/index-f8ca546b.js` — 关键 JS (read-only)
- `SKILL.md` — 项目总览 (待更新加入 chrome.qbQuickLinkEx API)