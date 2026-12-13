# QQBrowser 全量审计 (不删,只摸清楚)

> **日期**: 2026-08-29
> **目的**: 用户让摸全 QQBrowser 全部内容,先不删,知道删什么

---

## 1. 当前启动版本

**所有 QQBrowser 进程** (28 个 PID) 全部是:
- 路径: `C:\Program Files\QQBrowser\QQBrowser.exe`
- 版本: **21.7.7001.400** (Copyright 2026 Tencent. All rights reserved.)
- Internal Name: `qqbrowser_exe`
- FileDescription: `QQBrowser`

→ **当前真身就是 21.7**, 不是 14 个月前的老版本

---

## 2. 安装目录 `C:\Program Files\QQBrowser\`

### 2.1 顶层 exe (5 个 + gamesp + icons)

| 文件 | 大小 | 用途 |
|------|------|------|
| `QQBrowser.exe` | 2.78 MB | 主程序 launcher |
| `TsService.exe` | 2.38 MB | QQBrowser 安全服务 |
| `QBUpdateService.exe` | 0.57 MB | QQBrowser 更新服务 (对应 Windows 服务 `QQBrowserUpdateService`) |
| `TxBugReport.exe` | 0.87 MB | Bug 上报 |
| `uninst.exe` | 0.89 MB | 卸载器 (对应 HKLM Uninstall\QQBrowser) |
| `app.ico`, `navi.ico`, `navi2.ico` | <0.2 MB | 图标 |
| `gamesp\` | - | 游戏中心子目录 |
| `debug.log` | 0 | 运行日志 |

### 2.2 子目录 `21.7.7001.400\` (47 个文件, 总计约 360 MB)

核心 DLL:
- `chrome.dll` (266 MB) — 主渲染引擎 + 全部 chrome.* API + qbQuickLinkEx 等
- `FrameLoader.dll`, `chrome_elf.dll`, `chrome_wer.dll`
- `resources.pak` (17.7 MB), `chrome_100_percent.pak` (2.9 MB), `chrome_200_percent.pak` (5.3 MB)
- `icudtl.dat`, `v8_context_snapshot.bin`

QQBrowser 自家 DLL:
- `F1Assistant.dll` (6.6 MB), `PrScrnNew.dll` (5.2 MB), `shiply.dll` (6.5 MB)
- `QBClipboard.dll`, `QRCode.dll`, `TPGDecodeExtend.dll`, `qimei.dll`
- `Downloader.dll`, `ExportFavHtml.dll`, `wxapkg.dll`

QQBrowser 自家 exe:
- `QBDefaultBrowser.exe`, `QBDefProg.exe` + `QBDefProgHandler.dll`, `QBFileAssoc.dll`
- `QBPin.exe`, `QQBrowserFix.exe`, `QQBrowserLiveup.exe`, `QBUpdateService.exe`
- `crashpad_handler_.exe` + `crashpad_handler_extension.exe`

媒体 + 数据:
- `frame_icudtl.dat`, `icudtl.dat`, `nsis_skin.gt`, `switch_core`
- `download.wav`, `video.ico`, `tssafeedit.dat`, `compat.xml`
- `Dictionaries\en-US-10-1.bdic` (拼写检查)
- `Extensions\*.crx` (内置扩展包)
- `defprog\QBDefProg.exe` + `Handler.dll`
- `data\base.css, fancy.css, goe.js, manifest, pdf2htmlEX-64x64.png, pdf2htmlEX.min.js`

### 2.3 子目录 `21.2.8893.400\` (同样 47 个文件, 共约 360 MB)

**chrome.dll 264.57 MB** (21.7 是 266.11 MB, 差 1.5 MB)
**resources.pak 16.33 MB** (21.7 是 17.74 MB, 差 1.4 MB)
其他文件版本号不同

---

## 3. Windows 服务 (2 个 QQBrowser 相关)

| 服务名 | 显示名 | 状态 | 启动类型 |
|--------|--------|------|----------|
| `QQBrowserUpdateService` | QQBrowserUpdateService | Stopped | Manual |
| `QQPCRTP` | QQPCMgr RTP Service | Running | Automatic (QQ 电脑管家, 非 QQBrowser 自带) |
| `18730` | QQPCMgr Selfreparing Service | Stopped | Automatic (QQ 电脑管家) |

---

## 4. 注册表 (UTF-8 摸全)

### 4.1 HKLM `WOW6432Node\Tencent\QQBrowser`

```
HKLM\SOFTWARE\WOW6432Node\Tencent\QQBrowser
  InstallDir       = C:\Program Files\QQBrowser
  Exe              = C:\Program Files\QQBrowser\QQBrowser.exe
  InstallPackagePath = C:\Users\<用户名>\AppData\Local\Tencent\QQBrowser\User Data\Liveup\Temp\QQBrowser_Setup_x64_21.7.7001.400_release_21.7.0_21.7.0.100.exe

HKLM\SOFTWARE\WOW6432Node\Tencent\QQBrowser\Capabilities
  ApplicationName       = QQBrowser
  ApplicationDescription = QQBrowser
  \FileAssociations
    .htm .html .shtml .mht .xht .xhtml .mhtml → QQBrowser.File
    .pdf                  → QQBrowser.pdf
  \URLAssociations
    http https            → QQBrowser.Protocol
```

### 4.2 HKCU `SOFTWARE\Tencent\QQBrowser` (用户级, 22 个子键)

```
\Accelerators        # 50+ 快捷键 (ActivateNextTab, AddBookmark, BookmarkBarShow...)
\Advanced            # 高级选项
\Aio                 # 16 个 dock button (收藏/历史/微信/腾讯文档/翻译/PDF/小说...)
\AiPlus              # AI 功能开关
\AiSearch            # AI 搜索
\AutoInstall         # 自动安装
\BLBeacon            # 灯塔上报
\Bookmark            # 书签配置 (AddDefaultFolderUin = 1aa0f98249aa6cd7 ← 直达快链 folder id)
\bookmarSidebar      # 书签栏宽度
\BrowserState        # 窗口位置
\Capabilities        # 文件关联 (用户级覆盖)
\ClearData           # 退出时清除数据设置
\Common              # 启动URL + 默认引擎 (baidu.com) + 上次窗口
```

### 4.3 HKLM `Microsoft\Windows\CurrentVersion\Uninstall\QQBrowser`

```
DisplayName     = QQ浏览器
DisplayVersion  = 21.7.7001.400
Publisher       = 腾讯科技(深圳)有限公司
UninstallString = "C:\Program Files\QQBrowser\uninst.exe"
DisplayIcon     = C:\Program Files\QQBrowser\app.ico
URLInfoAbout    = https://www.qq.com
```

---

## 5. 密码管理工具 (Chrome Password Manager)

### 5.1 `User Data\Default\Login Data` (73728 bytes, 2026/8/29 17:23 还在写)

**11 个表**, 核心是 **`logins` 表 — 18 条密码记录**:

| 列 | 类型 | 说明 |
|---|---|---|
| origin_url | VARCHAR | 来源 URL |
| action_url | VARCHAR | action URL |
| username_element | VARCHAR | 用户名输入框 name |
| username_value | VARCHAR | 用户名 (明文) |
| password_element | VARCHAR | 密码输入框 name |
| password_value | **BLOB** | **AES-GCM 加密** (Chrome 80+ 前缀 `v10` = DPAPI on Windows) |
| signon_realm | VARCHAR | 登录域 |
| date_created | INTEGER | 创建时间 |
| blacklisted_by_user | INTEGER | 是否黑名单 |
| scheme | INTEGER | 0=basic, 1=digest, etc |
| password_type | INTEGER | 密码类型 |
| times_used | INTEGER | 使用次数 |
| form_data | BLOB | 表单数据 |
| id | INTEGER | 主键 |
| date_last_used | INTEGER | 最近使用 |
| date_password_modified | INTEGER | 密码修改时间 |

**样本**:
- `https://account.chsi.com.cn/passport/login` / `username=<手机号已脱敏>` / 密码加密 BLOB
- `https://account.live.com/password/Change` / 密码加密 BLOB
- 共 18 条记录 (`logins_diff` 也是 18, 用于 sync)

**其他表**:
- `stats` (9 条): `https://openapi.baidu.com/`, `http://192.168.4.1/` — 各种域的登录统计
- `insecure_credentials` (0 条): 不安全凭据标记
- `password_notes` (0 条): 密码备注

### 5.2 `User Data\Default\Login Data For Account` (61440 bytes, 2026/8/27 19:30)

**同样 schema**, 但 **`logins` 表 0 条** (空库!)
→ 21.7 引入的"账号隔离"机制: **每个登录的账号 (QQ/微信/腾讯视频等) 有独立密码数据库**
→ 用户当前登的 QQ 账号密码在 `Login Data`, 其他账号 (没登过的) 在 `Login Data For Account` (空)

### 5.3 `passkey_enclave_state` (66 bytes, 8/29 14:32)

WebAuthn / Passkey 加密状态文件 — 现代 Chrome/QQBrowser 支持硬件密钥 (YubiKey, Windows Hello 等)
**不是密码存储**, 是 Passkey 加密用的 enclave state

---

## 6. 全盘其他 QQBrowser 痕迹

| 路径 | 类型 | 来源 |
|------|------|------|
| `C:\Users\...\AppData\Local\Packages\QQBrowserOpen_fv0hcek9q9tbw\` | UWP Packages | Windows 应用包 (可能是 QQBrowser 的协议 handler 或 Edge 协议映射) |
| `C:\Users\...\AppData\Local\Temp\Tencent\QQBrowser\` | 临时 | Liveup 安装时解压用 |
| `C:\Users\...\AppData\Local\Tencent\QQBrowser\User Data\Liveup\Temp\QQBrowserLiveup.exe` | 临时 | 更新器下载的安装包 |
| `C:\Users\...\AppData\Roaming\Tencent\QQBrowser\` | Roaming 用户数据 | QQBrowser roaming 配置 |
| `C:\Users\...\AppData\Roaming\Tencent\QQBrowserDownloader\` | 下载器 | QQBrowser 自带下载器数据 |
| `C:\ProgramData\Lenovo\devicecenter\ico\QQBrowser.ico` | Lenovo 电脑管家 图标 |
| `C:\ProgramData\Lenovo\LeAppStore\ico\QQBrowser.ico` | Lenovo 应用商店 图标 |
| `C:\ProgramData\Tencent\QQPCMgr\MemScanIcon\QQBrowser_hk_.ico` | QQ 电脑管家 图标 |
| `C:\ProgramData\Tencent\QQPCMgr\NetworkMonIcon\qqbrowser.exe.ico` | QQ 电脑管家 网络监控 |
| `C:\Users\...\AppData\Roaming\腾讯电脑管家-全局搜\QMProcessIcon\QQBrowser.png` | QQ 电脑管家 全局搜 |
| `C:\Users\...\AppData\Local\ToDesk\ImageResources\AppIcon\QQBrowser.png` | ToDesk 远程桌面 图标 |
| `C:\Users\...\AppData\Roaming\dragfile_icon\QQBrowser_*.ico` | Windows 拖拽历史 |

---

## 7. 用户原始问题对照

### 7.1 "你找得到QQ浏览器的密码管理工具吗?"

✅ **找到了**:
- **`Login Data` (73728 bytes)** — Chrome Password Manager 主库,18 条密码
- **`Login Data For Account` (61440 bytes)** — 21.7 新增的账号隔离库 (空)
- **`passkey_enclave_state` (66 bytes)** — WebAuthn/Passkey enclave state

### 7.2 "现在它跟着的是哪个版本的qq浏览器"

✅ **21.7.7001.400** — 28 个进程全是这个版本 (2026/8/26 安装), 跟用户当前 30 个 tab 的是同一个

### 7.3 "MCP不是QQ浏览器的组件"

✅ 确认 — QQBrowser MCP 是 `QQBrowser_MCP\` 独立项目,跟 QQBrowser 二进制无依赖关系 (除了接管 9222 端口)
- QQBrowser 自带 47 个 DLL 都没有 MCP 相关
- chrome.dll 没 MCP 字符串
- 注册表 `HKCU\SOFTWARE\Tencent\QQBrowser\` 也没 MCP 痕迹
