<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Ren'Py 遊戲翻譯工具 Logo">

# Ren'Py 遊戲翻譯工具

**面向視覺小說漢化的一站式 AI 翻譯工作台**
<br>
<sub>從匯入遊戲自動解包、人物設定上下文精翻、版本無痛繼承，到編譯錯誤自動修復一鍵出包</sub>

<br>

[![最新版本](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=%E7%89%88%E6%9C%AC)](https://github.com/yschdxm/renpy-translator/releases)
[![總下載量](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=%E4%B8%8B%E8%BD%BD%E9%87%8F)](https://github.com/yschdxm/renpy-translator/releases)
[![支援平台](https://img.shields.io/badge/%E5%B9%B3%E5%8F%B0-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py 引擎](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![愛發電](https://img.shields.io/badge/%E7%88%B1%E5%8F%91%E7%94%B5-%E8%AF%B7%E6%88%91%E5%96%9D%E6%9D%AF%E5%A5%B6%E8%8C%B6-2563eb?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)

<br>

[直擊痛點](#為什麼需要它) · [核心能力](#核心能力一覽) · [漢化流程](#五步完成漢化) · [快速下載](#快速開始) · [完整使用說明](guide.md) · [開發與架構](#開發與技術架構) · [支援開發](#-支援開發)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Ren'Py 遊戲翻譯工具英雄鏡頭演示動畫" width="100%">
</picture>

</div>

<br>

## 為什麼需要它

用傳統方式漢化一部 Ren'Py 視覺小說，往往 80% 的精力都消耗在**解包報錯、機翻出戲、版本更新返工和匯出閃退**上。本工具圍繞漢化全鏈路的真實痛點重新設計：

| 傳統 Ren'Py 漢化的噩夢 | Ren'Py 遊戲翻譯工具的解法 |
| :--- | :--- |
| **解包與環境地獄**<br>`.rpa` 打包、`.rpyc` 無原始碼、Ren'Py 7.x / 8.x SDK 版本不匹配 | **選擇目錄或拖入 zip 一鍵建項**：自動識別引擎版本、優先下載匹配的 SDK、自動解包與反編譯，開箱即用 |
| **機翻割裂出戲**<br>人名亂翻、專有名詞前後打架、所有角色說話一個味 | **上下文感知 AI 精翻**：一次呼叫同步完成人名譯法 + 角色性格/口癖畫像，術語表自動沉澱，按批精準注入（更省 Token） |
| **漏翻 & 匯出崩引擎**<br>原始碼未包 `_()` 的按鈕漏翻、裸 `%` 報錯、寫死英文字型顯示方框 | **內嵌掃描 + 編譯錯誤自動修復出包**：本地掃描原始碼內嵌文字、可選 AI 審查、自動轉義裸 `%` 與替換譯文字型，匯出時用 SDK 校驗並嘗試自動修復編譯錯誤 |
| **遊戲一更新，漢化全白乾**<br>作者釋出新版後，數萬句舊譯文難以遷移對齊 | **一鍵「更新版本」就地升級**：已有譯文按原文精確繼承，微改句子模糊預填並生成複核表，升級失敗/取消自動回滾舊版 |
| **萬句批翻耗神 / 關窗即斷**<br>介面關了任務中斷、半夜半價 API 沒人守、難以交給 AI 助手操作 | **三端常駐 + 定時任務 + MCP 直連**：托盤/桌面/WebUI 獨立後臺執行，支援跨午夜定時批跑，可接入 Claude Code / Cursor 直接代操 |

---

## 核心能力一覽

新建專案時可選擇 41 個翻譯目標，包括簡體中文和繁體中文。每個專案固定一個目標，同一遊戲可從原遊戲備份分別建立多個譯本。介面語言可跟隨系統或手動切換，提示詞按介面語言和專案目標載入相應規則，舊自定義模板首次使用時可核對後保留。

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="五大核心能力一覽" width="100%">
  </picture>
</div>

<br>

### 劇情分支圖 & 人物關係圖譜（實驗功能）

除了翻譯與匯出主流程，還附帶兩套面向大型視覺小說的輔助視覺化檢視：

- **劇情分支圖**：靜態解析遊戲指令碼（選單選項、跳轉、呼叫、動態跳變靜態恢復），AI 為每個場景生成摘要；場景卡片附帶縮圖與翻譯進度著色（`綠=全譯` / `黃=部分` / `灰=未譯`），支援結局跳轉、搜尋自動展開命中路徑、按檔案過濾與增量更新。
- **人物關係圖譜**：AI 通讀臺詞推斷角色陣營與關係網路（支援陣營篩選、共現邊開關、手動增刪改，AI 重算保留人工關係），角色卡展示立繪頭像與關係列表。
- **引擎渲染（實驗）**：縮圖與立繪預設由 Pillow 合成；開啟後會執行遊戲程式碼，請僅對可信遊戲使用。程式改用遊戲自身的 Ren'Py 引擎在沙盒中回放渲染，支援真實 ATL 動畫、layeredimage 分層立繪與 CG。

> [!WARNING]
> **實驗功能說明**：劇情分支圖由指令碼靜態解析 + AI 摘要生成，人物關係圖譜由 AI 從臺詞推斷，**未經完整驗證，不能保證與遊戲實際劇情/人物關係完全一致**，僅供參考瀏覽，不影響翻譯與匯出主流程。
> 其中「引擎渲染」屬於實驗性中的實驗性功能，深度定製初始化的遊戲可能渲染失敗或不完整（失敗會明確報錯，不靜默回退；隨時可關閉開關切回 Pillow 合成）。

<details>
<summary><b>📋 展開檢視全部細分功能清單（專案管理 / 翻譯精修 / AI 模型 / 任務診斷）</b></summary>

<br>

- **專案管理**
  - 遊戲目錄或 zip 包一鍵建項，自動解包 `.rpa`、反編譯 `.rpyc`（僅 rpyc-only 遊戲需要 `unrpyc`）
  - Ren'Py 8.x / 7.x 雙引擎自動檢測並精確匹配 SDK（缺失時自動下載，無精確版本時退回同大版本並日志提示）
  - 自動檢測遊戲自帶目標語言譯本並彈窗提示處理，避免與 SDK 模板重複匯入
  - 支援專案整包匯出/匯入，以及相同目標語言的專案間按原文匹配複用譯文（衝突逐條對比）
- **人名翻譯 + 人物分析**
  - 自動提取角色定義（含 `DynamicCharacter` 與玩家可改名佔位符）
  - 單次 AI 呼叫同時完成人名翻譯 + 性格/說話風格/翻譯建議分析；臺詞超長自動分段，按模型上下文視窗動態計算批次
- **字串 / 對話精翻與校對**
  - 搜尋、狀態篩選（全部 / 未翻譯 / 已翻譯 / 失敗）、分頁、排序、按角色過濾
  - 多行編輯窗精修、篩選範圍預覽並批次替換、多選/行內一鍵清空回退未翻譯
  - 單條 / 勾選項 / 本頁 / 全部未譯 / 當前篩選 / 指定角色等翻譯範圍，啟動前確認、全程可隨時停止
  - 三檔翻譯模式（深度全效果 / 輕量含術語、人名和建議 / 純批次）一鍵切換 + 5 項細粒度上下文開關
  - 風格指南支援手寫或 AI 從臺詞抽樣生成；術語表支援視覺化增刪改與按來源篩選
  - 內嵌文字提取支援檢視原始碼上下文、單句精判、全部重判，原位標記後由 SDK 重生成模板入庫
- **遊戲匯出**
  - 一鍵填充對話/字串譯文、寫入角色名 `translate python` 覆蓋塊、注入譯文字型（含 `font_replacement_map`）與語言選擇入口
  - 自動處理 Ren'Py `%` 格式化陷阱（裸 `%` 轉義，`strftime`/`%(name)s` 保留）
  - 自動移除反編譯產生的 `.rpy` 讓成品包執行遊戲原生位元組碼（舊版專案無備份時會明確提示使用 SDK 重編位元組碼）
- **AI 模型配置**
  - 支援 OpenAI 相容介面和 Anthropic Messages 協定（DeepSeek、GPT、Claude、OpenRouter、OpenCode Go 等），多配置隨時切換即時生效且不打斷當前任務，支援「測試連線」
  - 思考模式三態開關（跟隨預設 / 開啟 / 關閉，相容 DeepSeek V4、GLM、豆包等同形 thinking 引數）；溫度留空即不傳送
  - OpenCode Go（`opencode.ai`）自動注入穩定 `x-opencode-session` 會話頭
  - 應用內「檢查更新」（GitHub Release），支援手動檢查與啟動時靜默自動檢測
- **任務系統與診斷**
  - 後臺持久化長任務 + 實時 SSE 日誌，任務中心抽屜 + 狀態列 + 執行角標；重新整理或重啟自動重連回放
  - 互動式任務可掛起等待人工確認（已有譯本檢測、內嵌複核），重新整理頁面後對話方塊自動重開
  - 同類任務互斥防重；翻譯可在本批完成後停止或立即中止；重試僅補原任務可確認範圍內的未完成項
  - 用量統計頁可按模型、Token 型別和專案檢視趨勢，支援分時計價和歷史費用重算，並可在請求日誌中檢查詳情。應用日誌支援按關鍵詞、級別和模組篩選，預設保留 30 天

</details>

---

## 五步完成漢化

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="五步漢化全自動工作流" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> 詳細的介面導覽、引數微調說明、內嵌文字複核流程與 MCP 客戶端配置，請參閱完整圖文版 [**《使用說明》**](guide.md)。

---

## 快速開始

### 1. 下載安裝

前往 [**Releases 頁面**](https://github.com/yschdxm/renpy-translator/releases) 下載對應系統的安裝包或便攜版：

| 平台 | 推薦格式 | 說明 |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | 安裝包免管理員許可權、已內建反編譯環境；便攜版解壓即用 |
| **macOS** | `*.dmg` | 原生 `.app` 封裝（架構以釋出包為準） |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | 提供 `x86_64` 與 `ARM64` 雙架構 |

### 2. 三步上手

1. **啟動應用**：執行後常駐系統托盤，右鍵托盤選單可隨時切換 `打开界面` / `用浏览器打开` / `退出服务`（WebUI 預設地址 `http://localhost:7861`）。
2. **配置 AI 模型**：進入「模型配置」新增服務商或自定義 OpenAI 相容介面（DeepSeek、Claude、GPT、OpenRouter、OpenCode Go 等），核對上下文視窗和最大輸出長度，點選「測試連線」後儲存並啟用。
3. **匯入遊戲開翻**：在「專案管理」中選擇遊戲目錄、拖入 `.zip` 壓縮包或使用原遊戲備份，選擇目標語言。建項時按需下載匹配的 Ren'Py SDK（也可在「路徑配置」提前手動下載）。

<details>
<summary><b>📁 資料目錄遷移與 rpyc-only 反編譯依賴說明</b></summary>

<br>

#### 資料目錄
- **便攜版**：沒有自定義路徑且目錄可寫時，資料預設存放在可執行檔案同級目錄。升級前請核對實際路徑，退出服務並另存完整備份。
- **安裝版**：Windows 安裝嚮導預設使用 `%LOCALAPPDATA%\renpy-translator`，安裝嚮導與應用內「路徑配置 → 資料目錄」均可自定義，應用內遷移前請將備份放在新舊目錄和安裝目錄之外；重複執行安裝包會自動識別現有版本，支援**原路徑原地更新**（沿用資料目錄）或全新安裝。安裝時可手動選擇語言，首次預設沿用 Windows 顯示語言，無相符語言時使用英文。升級預設沿用上次選擇，解除安裝時使用安裝語言。Windows 解除安裝時預設保留資料。互動式解除安裝時可確認刪除所示目錄中的應用程式資料（含專案和本機備份）。無訊息解除安裝一律保留資料。

#### 反編譯依賴（僅無原始碼的 rpyc-only 遊戲需要）
- Windows 安裝包和便攜 ZIP 均隨包提供 `unrpyc` 與 `python-embed`。只有檢測到缺少對應原始碼的 `.rpyc` 時才會呼叫它們。
- 開發環境或缺少元件的舊版 Windows 便攜包可下載 [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) 原始碼解壓重新命名為 `tools/unrpyc/`；凍結執行環境另需解壓 [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) 至 `tools/python-embed/`。未配置時遇到 rpyc-only 遊戲會在建項階段明確提示安裝方法。

</details>

---

## 開發與技術架構

開始貢獻前請閱讀 [開發入口](../../CONTRIBUTING.md)。其中包含隔離啟動、目錄職責、[前端與 UI](../../contributing/ui.md)、[測試矩陣](../../contributing/testing.md) 和 [提交與發版](../../contributing/delivery.md)。

**技術棧**：`FastAPI + SSE + SQLite (Python 3.12)` 後端 · `Vue 3 + TypeScript + Naive UI + Pinia` 前端 · `pywebview + pystray` 三端形態（系統托盤 / 桌面視窗 / 瀏覽器 WebUI）。

<details>
<summary><b>🛠️ 從原始碼執行與測試</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**執行模式**（WebUI 預設 `http://localhost:7861`，可透過環境變數 `PORT` 修改；改動前端後需在 `web/` 重新執行 `npm run build`）：

```bash
uv run python run.py              # 托盤模式（預設，自動開介面；開發時帶日誌控制檯）
uv run python run.py --mode gui   # 僅桌面視窗（關窗即退，服務留後臺）
uv run python run.py --mode web   # 僅開啟瀏覽器
uv run python run.py --mode server # 前臺服務（除錯用）
uv run python run.py --mode stop  # 停止後臺服務
```

**執行測試**：

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 跨平台打包與 CI 釋出</b></summary>

<br>

PyInstaller 不支援交叉編譯，GitHub Actions（`.github/workflows/build.yml`）在推送 `v*` tag 或手動觸發時自動按平台矩陣構建：

```text
renpy-translator-setup-<ver>-windows.exe          Windows 安裝包（Inno Setup）
renpy-translator-<ver>-windows-portable.zip       Windows 免安裝版
renpy-translator-<ver>-macos.dmg                  macOS（.app 封裝，架構以釋出包為準）
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux 通用免安裝（x86_64）
renpy-translator-<ver>-linux-aarch64.AppImage     Linux 通用免安裝（ARM64）
renpy-translator-<ver>-linux-amd64.tar.gz         Linux 便攜（x86_64）
renpy-translator-<ver>-linux-arm64.tar.gz         Linux 便攜（ARM64）
```

> 版本號自動取自 tag（如推送 `v0.3.0` → `0.3.0`）；手動觸發測試構建使用 `dev` 佔位。

**本地構建（Windows）**

在乾淨的構建工作區準備 `staging/tools/unrpyc` 和 `staging/tools/python-embed`。不要在已有使用者專案、配置或日誌的便攜目錄上執行打包。先生成安裝包，再為便攜 ZIP 加入解析元件。完整的依賴準備和跨平台步驟見 [構建工作流](../../.github/workflows/build.yml)。

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linux 桌面視窗依賴**：`python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1`（`.deb` / `.rpm` 已宣告自動安裝；缺少桌面依賴時可使用前臺服務和瀏覽器）。

</details>

<details>
<summary><b>🏗️ 核心設計、專案目錄樹與資料庫表結構</b></summary>

<br>

#### 核心設計
- **前後端分離**：FastAPI REST + SSE（服務端以 DB 為事件唯一事實源輪詢增量推送）；瀏覽器持有 UI 狀態，重新整理/關頁不丟任務。
- **托盤常駐**：服務、桌面視窗、瀏覽器均為獨立程序，介面全關後臺任務照常執行。
- **任務持久化**：任務與事件流落盤 `data/app.db`，重新整理重連自動回放；同類任務互斥；取消狀態統一歸一化（`cancelled` 不誤標 `failed`）。
- **SQLite 隔離**：每專案獨立 `project.db`，WAL 模式 + 例項級可重入鎖序列化併發讀寫，譯文逐條落庫。
- **錯誤診斷**：介面提示錯誤，應用日誌記錄脫敏上下文，可按需匯出診斷包。
- **資料根解析**：`rt_home` 優先順序：`RT_HOME` → 平台指標 → 程式旁指標 → 可寫的便攜目錄或平台資料目錄。

#### 專案結構

```text
renpy-translator/
├── run.py                     # 統一入口（tray/gui/web/server/stop）
├── renpy-translator.spec      # PyInstaller 打包配置（含惰性載入清單註釋）
├── installer/                 # Inno 指令碼 / RPM spec / desktop / 圖示生成
├── .github/workflows/         # 跨平台 CI 構建（冒煙含 health/deep 惰性依賴檢查）
├── tests/                     # pytest 測試（匯出癒合/批次重試/遷移預檢）
├── server/                    # FastAPI 後端
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # 任務系統（db 持久化 + 輪詢 SSE + ask/answer + 取消/互斥）
│   ├── mcp_service/           # MCP 接入層（Streamable HTTP @ /mcp + 精選/全量工具）
│   └── api/                   # REST 路由（session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system）
├── web/                       # Vue 3 + Vite + TS + Naive UI 前端
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # 純邏輯核心（與 UI 無關）
│   ├── db/                    # 專案庫（基礎表、內容、角色、術語、內嵌文字、更新、圖譜等倉庫）
│   ├── database.py            # db 包門面（from db import ProjectDatabase）
│   ├── translator.py          # AI 翻譯門面（批次/單條/人名/分析）
│   ├── llm_client.py          # OpenAI 相容客戶端（重試/錯誤分類）
│   ├── prompts.py / prompt_data.py   # prompt 模板與靜態參考資料
│   ├── token_budget.py        # token 預算統一計算（批次/上下文/輸出上限）
│   ├── translation_service.py # 翻譯編排（分批/上下文/落庫）
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # 劇情流靜態解析（分支/場景/動態跳變恢復，實驗功能）
│   ├── scene_builder.py / scene_composer.py   # 劇情圖構建 / 場景縮圖 Pillow 合成
│   ├── render_sandbox.py      # Ren'Py 引擎渲染沙盒（實驗性中的實驗性）
│   ├── ai_screener.py         # 內嵌文字 AI 審查
│   ├── source_tree.py         # 原始碼樹快取（預篩/精判 IO 複用）
│   ├── embedded_strings.py    # 內嵌文字提取/標記
│   ├── rt_home.py             # 資料根解析
│   ├── proc_registry.py       # 子程序登錄檔（退出統一殺程序樹，防孤兒程序）
│   ├── services/              # 業務服務層（建項/更新/匯出/人名/內嵌/劇情圖/關係圖 + game_pipeline 公共編排）
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # 使用者資料（不提交）
```

#### 資料庫表結構

| 表 | 說明 |
| :--- | :--- |
| `project_meta` | 專案後設資料（鍵值對） |
| `dialogues` | 對話翻譯（含 label 歸屬） |
| `ui_texts` | UI 字串翻譯 |
| `characters` | 角色資訊（人名 + 畫像 + 臺詞數，以 `id` 為主鍵） |
| `glossary` | 術語表 |
| `embedded_candidates` | 內嵌文字候選（AI 判定持久化） |
| `story_nodes` / `story_edges` | 劇情圖場景節點與跳轉邊（實驗功能） |
| `story_scenes` / `story_scene_edges` | 場景卡片、縮圖候選與歸屬（實驗功能） |
| `char_relations` / `char_avatars` | 人物關係與立繪頭像（實驗功能） |
| `data/app.db: jobs / job_events / settings` | 任務 / 事件流 / 全域性設定 |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | 定時任務 / LLM 呼叫軌跡 / 每日用量 |

</details>

---

## 致謝、許可與合規宣告

本專案基於 **MIT 許可** 釋出（見 [LICENSE](../../LICENSE)）。特別感謝以下開源專案：

- **[Ren'Py](https://github.com/renpy/renpy)**（[官網](https://www.renpy.org/)）—— 本工具依賴其 SDK 生成翻譯模板並作為匯出遊戲的執行引擎（MIT 為主、含部分 LGPL 元件，版權歸 Tom Rothamel 及貢獻者所有）。本工具不分發 SDK，由應用內引導使用者從官網下載。
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** —— `.rpyc` 反編譯器（MIT 許可，Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn），分發包內含其完整許可文字 `tools/unrpyc/LICENSE`。
- **Python Embeddable Package**（PSF 許可，`tools/python-embed/LICENSE.txt`）—— 僅隨 Windows 分發包附帶，用於凍結環境下的反編譯子程序。

> [!CAUTION]
> **使用前請務必確認**：
> 1. 本工具僅供**學習、研究與個人使用**，請僅翻譯自己擁有合法權利或已獲原作者明確授權的遊戲作品，切勿用於侵權分發或商業用途。
> 2. 翻譯與版本升級操作前建議提前備份原始遊戲檔案。
> 3. 使用本工具即表示您已閱讀並同意下方完整免責宣告，並自行承擔相關法律與使用責任。

<details>
<summary><b>📜 展開檢視完整免責宣告（9 條完整法律條款）</b></summary>

<br>

#### 1. 工具用途
本工具（Ren'Py 遊戲翻譯工具）僅供**學習、研究和個人使用**。本工具的設計目的是幫助使用者翻譯**自己擁有合法權利**的遊戲作品，或**已獲得原作者明確授權**的遊戲作品。

#### 2. 使用者責任
使用本工具的使用者應：
- **遵守當地法律法規**：確保您的使用行為符合所在國家和地區的法律法規
- **尊重智慧財產權**：僅翻譯您擁有合法權利或已獲授權的遊戲作品
- **獲取合法授權**：在翻譯任何遊戲之前，請確保已獲得原作者或版權持有人的明確授權
- **承擔使用責任**：使用者對使用本工具產生的一切後果承擔全部責任

#### 3. 法律合規
請注意，不同國家和地區對以下內容有不同的法律規定：
- **版權法**：翻譯權屬於著作權的一部分，未經授權翻譯可能構成侵權
- **內容法規**：各國對數字內容的傳播有不同的規定
- **數字版權**：DMCA 等法律對數字內容有特殊規定
- **出口管制**：某些內容可能受出口管制法規限制

**使用者有責任瞭解並遵守所在地區的相關法律法規。**

#### 4. 開發者免責
本工具的開發者：
- **不生產、不儲存、不傳播**任何遊戲內容
- **不鼓勵、不支援任何形式的侵權行為**
- **不對使用者的使用行為承擔任何法律責任**
- **不對因使用本工具造成的任何直接或間接損失承擔責任**
- **保留隨時修改、更新或終止本工具的權利**

#### 5. 版權宣告
- Ren'Py 引擎版權歸 [Tom Rothamel](https://www.renpy.org/) 所有
- 本工具僅為輔助翻譯工具，不擁有任何遊戲的版權
- 翻譯後的遊戲版權歸原作者所有
- 使用者應尊重原作者的智慧財產權和勞動成果

#### 6. 禁止行為
嚴禁將本工具用於：
- 未經授權翻譯受版權保護的作品
- 分發未經授權的翻譯作品
- 侵犯他人智慧財產權
- 傳播違法內容
- 任何違法行為

#### 7. 免責條款
**本工具按“現狀”提供，不作任何明示或暗示的保證。在任何情況下，開發者均不對以下情況承擔責任：**
- 任何直接、間接、附帶、特殊、懲罰性或後果性損害
- 因違反當地法律而產生的任何後果
- 因侵犯版權而產生的任何索賠

#### 8. 使用即表示同意
使用本工具即表示您：
- 已閱讀、理解並同意本免責宣告的所有條款
- 確認您所在地區允許使用本工具
- 承諾遵守所有適用的法律法規

#### 9. 法律適用
本免責宣告的解釋和執行應適用開發者所在地區的法律。任何爭議應透過友好協商解決。

*最後提醒：請尊重遊戲開發者的勞動成果，支援正版遊戲；請遵守當地法律法規，尊重智慧財產權；本工具僅供學習研究，請勿用於商業用途。*

</details>

---

## 💝 支援開發

本工具免費、開源，使用第三方模型可能產生費用。如果它為你的漢化工作節省了大量時間，歡迎點一顆 **Star**，或透過下方方式請作者喝杯咖啡——你的每一份支援都會化作後續的功能更新與問題修復：

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="給個 Star 吧～" width="660">
</a>

<sub>🐳 應援圖來自 <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a> —— 按 GitHub Star 數自動升檔的大肥魚 README 應援圖服務，也給自己的倉庫掛一條吧</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="在愛發電支援我"></a>

<br>

| 支付寶 | 微信支付 |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="支付寶收款碼" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="微信支付收款碼" height="320"> |

*不方便掃碼？也歡迎在 [愛發電](https://ifdian.net/a/yschdxm) 上支援，那裡可以留下你想看的功能需求。*

</div>
