<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Ren'Py 遊戲翻譯工具 Logo">

# Ren'Py 遊戲翻譯工具

**面向視覺小說中文化的一站式 AI 翻譯工作台**
<br>
<sub>從匯入遊戲自動解包、結合角色側寫與上下文精準翻譯、版本更新自動繼承，到編譯錯誤自動修復並一鍵匯出成品</sub>

<br>

[![最新版本](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=%E6%9C%80%E6%96%B0%E7%89%88%E6%9C%AC)](https://github.com/yschdxm/renpy-translator/releases)
[![總下載量](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=%E7%B8%BD%E4%B8%8B%E8%BC%89%E9%87%8F)](https://github.com/yschdxm/renpy-translator/releases)
[![支援平台](https://img.shields.io/badge/%E6%94%AF%E6%8F%B4%E5%B9%B3%E5%8F%B0-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py 引擎](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![愛發電](https://img.shields.io/badge/Afdian-%E6%94%AF%E6%8F%B4%E9%96%8B%E7%99%BC-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[直擊痛點](#為什麼需要它) · [核心能力](#核心能力一覽) · [中文化流程](#五步完成中文化) · [快速下載](#快速開始) · [完整使用說明](guide.md) · [開發與架構](#開發與技術架構) · [支援開發](#-支援開發)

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

**匯入**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**匯出**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (實驗性功能)

完整解壓縮 Android ZIP，依 README.txt 安裝 APK。首次啟動時，選取分卷所在的資料夾，或一次選取所有 .rtdata 檔案。安裝說明和應用程式內的分卷提示使用專案目標語言，系統檔案選擇器使用裝置語言。

- **原始結構 ZIP**　成功後取代同名檔案。
- **依平台打包**　各平台成品依批次保留。

<br>

## 為什麼需要它

用傳統方式中文化一部 Ren'Py 視覺小說，往往 80% 的精力都消耗在**解包報錯、機器翻譯破壞沉浸感、版本更新後重新作業，以及匯出後閃退**上。本工具針對中文化全流程的實際問題重新設計：

| 傳統 Ren'Py 中文化的噩夢 | Ren'Py 遊戲翻譯工具的解法 |
| :--- | :--- |
| **解包與環境問題**<br>`.rpa` 打包、`.rpyc` 無原始碼、Ren'Py 7.x / 8.x SDK 版本不相符 | **選擇目錄或拖入 ZIP，一鍵建立專案**：自動辨識引擎版本、優先下載相符的 SDK、自動解包與反編譯，即可使用 |
| **機器翻譯破壞沉浸感**<br>人名亂翻、專有名詞前後不一致、所有角色說話語氣相同 | **理解上下文的 AI 精準翻譯**：單次呼叫同步完成人名譯法與角色性格、口癖側寫，術語自動累積，按批精準加入提示詞（更節省 Token） |
| **漏譯與匯出後引擎崩潰**<br>原始碼未包 `_()` 的按鈕漏譯、單獨出現的 `%` 造成錯誤、寫死英文字型而顯示方框 | **內嵌掃描與編譯錯誤自動修復**：以本機規則掃描原始碼中的內嵌文字，可選用 AI 審查，自動跳脫單獨出現的 `%` 並替換譯文字型。匯出時使用 SDK 驗證，並嘗試自動修復編譯錯誤 |
| **遊戲一更新，中文化成果付諸流水**<br>作者發布新版後，數萬句舊譯文難以遷移對齊 | **一鍵「更新版本」直接升級原專案**：既有譯文依原文精確繼承，微幅修改的句子會模糊預填並產生複核表，升級失敗或取消時自動回復舊版 |
| **大量批次翻譯耗時／關窗即中斷**<br>關閉介面導致任務中斷、半夜低價 API 無人看管、難以交由 AI 助理操作 | **三種入口常駐＋排程任務＋MCP 直接連接**：系統匣／桌面／WebUI 均在背景獨立執行，支援跨越午夜定時批次執行，可連接 Claude Code／Cursor 直接操作 |

---

## 核心能力一覽

建立新專案時可選擇 41 種翻譯目標，包括簡體中文與繁體中文。每個專案固定一種目標語言，同一遊戲可從原遊戲備份分別建立多個譯本。介面語言可跟隨系統或手動切換，提示詞會依介面語言與專案目標載入相應規則，舊自訂範本首次使用時可核對後保留。

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="五大核心能力一覽" width="100%">
  </picture>
</div>

<br>

### 劇情分支圖 & 人物關係圖譜（實驗功能）

除了翻譯與匯出主流程，還附帶兩套供大型視覺小說使用的輔助視覺化檢視：

- **劇情分支圖**　以靜態方式解析遊戲腳本（選單選項、跳轉、呼叫、動態跳變靜態恢復），AI 為每個場景產生摘要。場景卡片附帶縮圖與翻譯進度著色（`綠＝全部已譯` / `黃＝部分已譯` / `灰＝未譯`），支援結局跳轉、搜尋時自動展開符合的路徑、依檔案篩選與增量更新。
- **人物關係圖譜**　AI 通讀台詞以推斷角色陣營與關係網絡（支援陣營篩選、共同出現連線開關、手動新增、修改與刪除，AI 重算時保留人工關係），角色卡展示立繪頭像與關係清單。
- **引擎渲染（實驗）**　縮圖與立繪預設由 Pillow 合成。開啟後會執行遊戲程式碼，請只對可信遊戲使用。程式會改用遊戲本身的 Ren'Py 引擎在沙盒中回放渲染，支援真實 ATL 動畫、layeredimage 分層立繪與 CG。

> [!WARNING]
> **實驗功能說明**　劇情分支圖來自腳本靜態解析與 AI 摘要，人物關係圖譜由 AI 依台詞推斷，**未經完整驗證，無法保證與遊戲實際劇情或人物關係完全一致**，僅供參考檢視，不影響翻譯與匯出主流程。
> 「引擎渲染」更是實驗功能中的實驗功能，深度自訂初始化的遊戲可能渲染失敗或不完整（失敗時會明確顯示錯誤，不會靜默回復。隨時可關閉開關，切回 Pillow 合成）。

<details>
<summary><b>📋 展開查看全部細分功能清單（專案管理／翻譯精修／AI 模型／任務診斷）</b></summary>

<br>

- **專案管理**
  - 從首頁的專案庫可以同時開啟多個專案，每個專案各有獨立的分頁。若要並排查看兩個專案，可將一個專案分頁拖出視窗，或按 `Ctrl+Shift+M` 開啟獨立視窗。按 `Ctrl+Shift+Alt+M` 可將目前分頁移回主視窗。
  - 專案預設使用全域模型。在專案的「翻譯模式」中可指定其他設定。刪除指定的設定後，須重新選擇才能繼續呼叫模型。
  - 將專案分頁拖到另一個視窗的分頁列即可合併。移走或關閉副視窗的最後一個分頁後，視窗會自動關閉。本機會自動儲存編輯草稿，按下「儲存」才會寫入專案。
  - 更新、重新命名或刪除專案前，請先儲存變更並關閉該專案的分頁。
  - 選擇遊戲目錄或 ZIP，一鍵建立專案，自動解包 `.rpa` 並反編譯 `.rpyc`（只有 rpyc-only 遊戲需要 `unrpyc`）
  - 自動偵測 Ren'Py 8.x／7.x 並精確比對 SDK（缺少時自動下載，無精確版本時改用相同主版本並記錄提示）
  - 自動偵測遊戲內建的目標語言譯本，並彈出視窗提示處理，避免與 SDK 範本重複匯入
  - 支援專案整包匯出／匯入，以及目標語言相同的專案間依原文比對、重用譯文（衝突逐條對照）
- **人名翻譯與人物分析**
  - 自動擷取角色定義（包含 `DynamicCharacter` 與供玩家改名的佔位符）
  - 若能辨識留白即採用預設姓名的腳本，譯版會顯示預設姓名的譯文，保留玩家自行輸入的名字。
  - 單次 AI 呼叫同時完成人名翻譯與性格、說話風格、翻譯建議分析。台詞過長時自動分段，並依模型上下文視窗動態計算批次
- **字串／對話精準翻譯與校對**
  - 搜尋、狀態篩選（全部／未翻譯／已翻譯／失敗）、分頁、排序與依角色篩選
  - 多行編輯視窗精修、預覽篩選範圍並批次取代、多選或行內一鍵清空譯文並回到未翻譯狀態
  - 單條／已勾選項目／本頁／全部未譯／目前篩選結果／指定角色等翻譯範圍，啟動前確認，全程可隨時停止
  - 三種翻譯模式（深度完整效果／輕量含術語、人名與建議／純批次）可一鍵切換，另有 5 項細部上下文開關
  - 風格指南可手動撰寫，或由 AI 從台詞抽樣產生。術語表支援以介面新增、修改、刪除、檢視擷取來源及依新增方式篩選
  - 擷取內嵌文字時，可追蹤傳給介面顯示的固定文字，對照原始碼上下文審查，確認後寫入翻譯表
- **遊戲匯出**
  - 一鍵填入對話／字串譯文、寫入角色名稱 `translate python` 覆寫區塊、加入譯文字型（含 `font_replacement_map`）與語言切換入口
  - 自動處理 Ren'Py `%` 格式化問題（跳脫單獨出現的 `%`，保留 `strftime`／`%(name)s`）
  - 自動移除反編譯產生的 `.rpy`，讓成品執行遊戲原生位元組碼（舊版專案無備份時，會明確提示使用 SDK 重新編譯的位元組碼）
- **AI 模型設定**
  - 支援 OpenAI 相容端點與 Anthropic Messages 協定（DeepSeek、GPT、Claude、OpenRouter、OpenCode Go 等），多組設定可隨時切換並立即生效，不會中斷目前任務，並支援「測試連線」
  - 思考模式提供三種狀態（依預設／開啟／關閉），相容 DeepSeek V4、GLM、豆包等使用相同 thinking 參數的模型。溫度留空時不傳送
  - OpenCode Go（`opencode.ai`）自動加入穩定的 `x-opencode-session` 工作階段標頭
  - 在偏好設定中查看「關於」並手動檢查更新。應用程式也可在啟動時於背景檢查 GitHub Releases。
- **任務系統與診斷**
  - 長時間執行的背景任務會持續儲存進度，並提供即時 SSE 日誌。從首頁側邊欄開啟任務中心，在分頁列切換主題。專案內有任務抽屜、狀態列與執行標記。重新整理或重新啟動後會自動重新連線並回放日誌。
  - 切回首頁或關閉專案分頁都不會取消背景工作。
  - 進度條下方的日誌按時間記錄階段、批次和結果。系統會拒絕與執行中任務衝突的新任務和一般修改。模型翻譯期間仍可手動儲存譯文，但系統會拒絕批次清空相關譯文等破壞性操作。請等原任務結束後再試。
  - 支援 15 種排程任務。自動掃描內嵌文字只使用本機規則，不呼叫模型，無須確認。校驗原遊戲備份時，只會檢查目標專案已連結的備份。
  - 互動式任務可暫停等待人工確認（既有譯本偵測、內嵌複核），重新整理頁面後對話方塊會自動重開
  - 翻譯可在本批完成後停止或立即中止，重試只會補處理原任務可確認範圍內尚未完成的項目
  - 批次翻譯對話或介面文字時，已建立的回應串流中斷後會自動重試。每個請求含首次最多嘗試 3 次，可能重複計費。等候首次回應逾時或閒置逾時仍會停止任務。
  - 用量統計頁可依模型、Token 類型與專案查看趨勢，支援分時計價與歷史費用重算，也可在請求日誌中檢查明細。應用程式日誌支援依關鍵字、等級與模組篩選，預設保留 30 天
  - **首頁 → 設定 → 用量統計 → 配額與預算 · 僅限本機** 預算警示只會發出提醒。嚴格預算會阻擋餘額不足、缺少單價或尚未核實計費上限的請求。

</details>

---

## 五步完成中文化

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="五步中文化全自動工作流" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> 詳細的介面導覽、參數微調說明、內嵌文字複核流程與 MCP 用戶端設定，請參閱完整圖文版 [**《使用說明》**](guide.md)。

---

## 快速開始

### 1. 下載安裝

前往 [**Releases 頁面**](https://github.com/yschdxm/renpy-translator/releases) 下載適用系統的安裝檔或免安裝版本：

| 平台 | 推薦格式 | 說明 |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | 安裝檔免系統管理員權限，已內建反編譯環境。免安裝版解壓即可使用 |
| **macOS** | `*.dmg` | 原生 `.app` 封裝（架構以釋出包為準） |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | 提供 `x86_64` 與 `ARM64` 雙架構 |

### 2. 三步上手

在「首頁」管理專案、設定模型、查看用量和應用程式日誌。

1. **啟動應用程式**　執行後常駐系統匣，按右鍵開啟選單，可隨時選擇 `開啟介面` / `用瀏覽器開啟` / `結束服務`（WebUI 預設位址為 `http://localhost:7861`）。 **偏好設定 → 區域網路服務** · 預設關閉，開啟後透過 HTTPS 存取。
   本機服務和區域網路服務的慣用連接埠預設分別為 7861 和 7862。若慣用連接埠已被占用或由系統保留，該服務會自動選擇可用的連接埠，並顯示原定與實際使用的位址。設定維持不變，下次啟動該服務時仍會優先嘗試原連接埠。
   請在偏好設定的「區域網路服務」中查看實際的 HTTPS 位址。MCP 使用本機服務實際監聽的連接埠。位址變更時，請從設定頁面一鍵複製新的 MCP 位址，並更新外部用戶端的 URL。
2. **設定 AI 模型**　進入「模型設定」新增服務供應商或自訂 OpenAI 相容端點（DeepSeek、Claude、GPT、OpenRouter、OpenCode Go 等），核對上下文視窗與最大輸出長度，按一下「測試連線」後儲存並啟用。
3. **匯入並開始翻譯**　在「專案管理」中選擇遊戲目錄、拖入 `.zip` 壓縮檔，或使用原遊戲備份，再選擇目標語言。建立專案時會視需要下載相符的 Ren'Py SDK（也可在「路徑設定」事先手動下載）。

<details>
<summary><b>📁 資料目錄遷移與 rpyc-only 反編譯依賴說明</b></summary>

<br>

#### 資料目錄
- **免安裝版**　未指定自訂路徑且目錄可寫入時，資料預設存放在執行檔的同一層目錄。升級前請核對實際路徑、結束服務並另存完整備份。
- **安裝版**　Windows 安裝精靈預設使用 `%LOCALAPPDATA%\renpy-translator`，安裝精靈與應用程式內「路徑設定 → 資料目錄」均可自訂。在應用程式內遷移前，請將備份放在新舊目錄與安裝資料夾之外。重複執行安裝檔時，會自動辨識現有版本，支援**在原路徑直接更新**（沿用資料目錄）或全新安裝。安裝時可手動選擇語言，首次預設沿用 Windows 顯示語言，未相符時使用英文。升級預設沿用上次選擇，解除安裝時沿用安裝語言。Windows 解除安裝預設保留資料。互動式解除安裝時，可確認刪除所示目錄中的應用程式資料（包含專案與本機備份）。無訊息解除安裝一律保留資料。

#### 反編譯依賴（僅無原始碼的 rpyc-only 遊戲需要）
- Windows 安裝檔與免安裝 ZIP 均內附 `unrpyc` 與 `python-embed`。只有偵測到缺少對應原始碼的 `.rpyc` 時，程式才會呼叫它們。
- 開發環境或缺少元件的舊版 Windows 免安裝檔，可下載 [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) 原始碼，解壓後重新命名為 `tools/unrpyc/`。凍結執行環境另需將 [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) 解壓至 `tools/python-embed/`。尚未設定時遇到 rpyc-only 遊戲，會在建立專案階段明確提示安裝方法。

</details>

---

## 開發與技術架構

參與開發前，請閱讀 [開發入口](../../CONTRIBUTING.md)。其中包含隔離啟動、目錄職責、[前端與 UI](../../contributing/ui.md)、[測試矩陣](../../contributing/testing.md) 與 [提交與發版](../../contributing/delivery.md)。

**技術架構**　`FastAPI + SSE + SQLite (Python 3.12)` 後端 · `Vue 3 + TypeScript + Naive UI + Pinia` 前端 · `pywebview + pystray` 三種入口（系統匣／桌面視窗／瀏覽器 WebUI）。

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

**執行模式**（WebUI 預設為 `http://localhost:7861`，可透過環境變數 `PORT` 修改。變更前端後，須在 `web/` 重新執行 `npm run build`）：

```bash
uv run python run.py              # 系統匣模式（預設，自動開啟介面。開發時顯示日誌主控台）
uv run python run.py --mode gui   # 只開啟桌面視窗（關閉視窗即結束，服務留在背景）
uv run python run.py --mode web   # 只開啟瀏覽器
uv run python run.py --mode server # 前景服務（供除錯）
uv run python run.py --mode stop  # 停止背景服務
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

PyInstaller 不支援交叉編譯。GitHub Actions（`.github/workflows/build.yml`）會在推送 `v*` 標籤或手動觸發時，依平台矩陣自動建置：

```text
renpy-translator-setup-<ver>-windows.exe          Windows 安裝檔（Inno Setup）
renpy-translator-<ver>-windows-portable.zip       Windows 免安裝版
renpy-translator-<ver>-macos.dmg                  macOS（.app 封裝，架構以發布檔為準）
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux 通用免安裝版（x86_64）
renpy-translator-<ver>-linux-aarch64.AppImage     Linux 通用免安裝版（ARM64）
renpy-translator-<ver>-linux-amd64.tar.gz         Linux 免安裝版（x86_64）
renpy-translator-<ver>-linux-arm64.tar.gz         Linux 免安裝版（ARM64）
```

> 版本號自動取自標籤（例如推送 `v0.3.0` → `0.3.0`）。手動觸發測試建置時使用 `dev` 作為佔位。

**本機建置（Windows）**

在乾淨的建置工作區準備 `staging/tools/unrpyc` 與 `staging/tools/python-embed`。請勿在已有使用者專案、設定或日誌的免安裝目錄上執行打包。先產生安裝檔，再為免安裝 ZIP 加入解析元件。完整的相依套件準備與跨平台步驟，請見 [建置工作流程](../../.github/workflows/build.yml)。

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linux 桌面視窗相依套件**　`python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1`（`.deb`／`.rpm` 已宣告自動安裝。缺少桌面相依套件時，可使用前景服務與瀏覽器）。

</details>

<details>
<summary><b>🏗️ 核心設計、專案目錄樹與資料庫表結構</b></summary>

<br>

#### 核心設計
- **前後端分離** · FastAPI REST + SSE. 每個視窗透過一條 SSE 連線即時顯示工作進度和模型輸出。重新連線時會補齊已儲存的工作記錄，不會重新傳送模型請求。
- **系統匣常駐**　服務、桌面視窗與瀏覽器都是獨立程序，介面全部關閉後，背景任務照常執行。
- **任務持久化**　任務與事件流寫入 `data/app.db`，重新整理並重新連線後自動回放。互相衝突的任務無法同時執行，取消狀態統一標準化（`cancelled` 不會誤標為 `failed`）。
- **SQLite 隔離**　每個專案各有獨立的 `project.db`，以 WAL 模式與執行個體層級的可重入鎖，將並行讀寫序列化，譯文逐條寫入資料庫。
- **錯誤診斷**　介面顯示錯誤，應用程式日誌記錄去識別化上下文，可視需要匯出診斷包。
- **資料根路徑解析**　`rt_home` 的優先順序為 `RT_HOME` → 平台指標 → 程式旁指標 → 可寫入的免安裝目錄或平台資料目錄。

#### 專案結構

```text
renpy-translator/
├── run.py                     # 統一入口（tray/gui/web/server/stop）
├── renpy-translator.spec      # PyInstaller 打包設定（含惰性載入清單註釋）
├── installer/                 # Inno 指令碼 / RPM spec / desktop / 圖示產生
├── .github/workflows/         # 跨平台 CI 建置（冒煙含 health/deep 惰性依賴檢查）
├── tests/                     # pytest 測試（匯出癒合/批次重試/遷移預檢）
├── server/                    # FastAPI 後端
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # 工作記錄、進度推送、問答、取消和互斥
│   ├── mcp_service/           # MCP 接入層（Streamable HTTP @ /mcp + 精選/全量工具）
│   └── api/                   # REST 路由（session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system）
├── web/                       # Vue 3 + Vite + TS + Naive UI 前端
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # 純邏輯核心（與 UI 無關）
│   ├── db/                    # 專案資料庫（基礎表、內容、角色、術語、內嵌文字、更新、圖譜等儲存庫）
│   ├── database.py            # db 包門面（from db import ProjectDatabase）
│   ├── translator.py          # AI 翻譯門面（批次/單條/人名/分析）
│   ├── llm_client.py          # OpenAI 相容客戶端（重試/錯誤分類）
│   ├── prompts.py / prompt_data.py   # prompt 範本與靜態參考資料
│   ├── token_budget.py        # token 預算統一計算（批次/上下文/輸出上限）
│   ├── translation_service.py # 翻譯編排（分批/上下文/落庫）
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # 劇情流程靜態解析（分支／場景／動態跳變恢復，實驗功能）
│   ├── scene_builder.py / scene_composer.py   # 劇情圖建置 / 場景縮圖 Pillow 合成
│   ├── render_sandbox.py      # Ren'Py 引擎渲染沙盒（實驗性中的實驗性）
│   ├── ai_screener.py         # 內嵌文字 AI 審查
│   ├── source_tree.py         # 原始碼樹快取（預篩/精判 IO 複用）
│   ├── embedded_strings.py    # 內嵌文字擷取/標記
│   ├── rt_home.py             # 資料根解析
│   ├── proc_registry.py       # 子程序登錄檔（結束時統一終止程序樹，防止孤兒程序）
│   ├── services/              # 業務服務層（建立專案／更新／匯出／人名／內嵌／劇情圖／關係圖與 game_pipeline 共用編排）
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # 使用者資料（不納入版本控制）
```

#### 資料庫表結構

| 表 | 說明 |
| :--- | :--- |
| `project_meta` | 專案後設資料（鍵值對） |
| `dialogues` | 對話翻譯（含 label 歸屬） |
| `ui_texts` | UI 字串翻譯 |
| `characters` | 角色資訊（人名 + 畫像 + 台詞數，以 `id` 為主鍵） |
| `glossary` | 術語表 |
| `embedded_candidates` | 內嵌文字候選（AI 判定持久化） |
| `story_nodes` / `story_edges` | 劇情圖場景節點與跳轉邊（實驗功能） |
| `story_scenes` / `story_scene_edges` | 場景卡片、縮圖候選與歸屬（實驗功能） |
| `char_relations` / `char_avatars` | 人物關係與立繪頭像（實驗功能） |
| `data/app.db: jobs / job_events / settings` | 任務 / 事件流 / 全域設定 |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | 定時任務 / LLM 呼叫軌跡 / 每日用量 |

</details>

---

## 致謝、許可與合規宣告

本專案以 **MIT 許可** 發布（見 [LICENSE](../../LICENSE)）。特別感謝下列開放原始碼專案：

- **[Ren'Py](https://github.com/renpy/renpy)**（[官方網站](https://www.renpy.org/)）　本工具使用其 SDK 產生翻譯範本，並以其作為匯出遊戲的執行引擎（主要採 MIT 許可，包含部分 LGPL 元件，著作權歸 Tom Rothamel 與貢獻者所有）。本工具不散布 SDK，而是在應用程式內引導使用者從官方網站下載。
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**　`.rpyc` 反編譯器（MIT 許可，Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn），發布檔內含完整許可文字 `tools/unrpyc/LICENSE`。
- **Python Embeddable Package**（PSF 許可，`tools/python-embed/LICENSE.txt`）　只隨 Windows 發布檔附帶，供凍結環境下的反編譯子程序使用。

> [!CAUTION]
> **使用前請務必確認**
> 1. 本工具只供**學習、研究與個人使用**，請只翻譯自己擁有合法權利，或已獲原作者明確授權的遊戲作品，切勿用於侵權散布或商業用途。
> 2. 進行翻譯與版本升級前，建議先備份原始遊戲檔案。
> 3. 使用本工具即表示您已閱讀並同意下方完整免責聲明，並自行承擔相關法律與使用責任。

<details>
<summary><b>📜 展開查看完整免責聲明（9 條完整法律條款）</b></summary>

<br>

#### 1. 工具用途
本工具（Ren'Py 遊戲翻譯工具）只供**學習、研究與個人使用**。其設計目的是協助使用者翻譯**自己擁有合法權利**的遊戲作品，或**已獲原作者明確授權**的遊戲作品。

#### 2. 使用者責任
使用本工具的使用者應做到下列事項。
- **遵守當地法律規範**　確保您的使用行為符合所在國家與地區的法律規範。
- **尊重智慧財產權**　只翻譯您擁有合法權利或已獲授權的遊戲作品。
- **取得合法授權**　翻譯任何遊戲前，請確保已獲原作者或著作權持有人的明確授權。
- **承擔使用責任**　使用者對使用本工具產生的一切後果承擔全部責任。

#### 3. 法律合規
請注意，不同國家與地區對下列事項有不同的法律規定。
- **著作權法**　翻譯權屬於著作權的一部分，未經授權翻譯可能構成侵權。
- **內容法規**　各國對數位內容的散布有不同規定。
- **數位著作權**　DMCA 等法律對數位內容有特殊規定。
- **出口管制**　某些內容可能受出口管制法規限制。

**使用者有責任瞭解並遵守所在地區的相關法律規範。**

#### 4. 開發者免責
本工具的開發者：
- **不製作、不儲存、不散布**任何遊戲內容。
- **不鼓勵、不支援任何形式的侵權行為**。
- **不對使用者的使用行為承擔任何法律責任**。
- **不對因使用本工具造成的任何直接或間接損失承擔責任**。
- **保留隨時修改、更新或終止本工具的權利**。

#### 5. 版權宣告
- Ren'Py 引擎著作權歸 [Tom Rothamel](https://www.renpy.org/) 所有。
- 本工具只是輔助翻譯工具，不擁有任何遊戲的著作權。
- 翻譯後的遊戲著作權歸原作者所有。
- 使用者應尊重原作者的智慧財產權與創作成果。

#### 6. 禁止行為
嚴禁將本工具用於下列行為。
- 未經授權翻譯受著作權保護的作品。
- 散布未經授權的翻譯作品。
- 侵犯他人智慧財產權。
- 散布違法內容。
- 任何違法行為。

#### 7. 免責條款
**本工具依「現狀」提供，不作任何明示或默示的保證。在任何情況下，開發者均不對下列情況承擔責任。**
- 任何直接、間接、附帶、特殊、懲罰性或衍生性損害。
- 因違反當地法律而產生的任何後果。
- 因侵犯著作權而產生的任何賠償請求。

#### 8. 使用即表示同意
使用本工具即表示您同意下列事項。
- 已閱讀、理解並同意本免責聲明的所有條款。
- 確認您所在地區允許使用本工具。
- 承諾遵守所有適用的法律規範。

#### 9. 法律適用
本免責聲明的解釋與執行，應適用開發者所在地區的法律。任何爭議應透過友善協商解決。

*最後提醒：請尊重遊戲開發者的創作成果，支持正版遊戲。請遵守當地法律規範，尊重智慧財產權。本工具只供學習研究，請勿用於商業用途。*

</details>

---

## 💝 支援開發

本工具免費、開放原始碼，使用第三方模型可能產生費用。如果它為你的中文化工作節省了大量時間，歡迎按一顆 **Star**，或透過下方方式請作者喝杯咖啡。你的每一份支持，都會成為後續功能更新與問題修復的動力：

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="給個 Star 吧～" width="660">
</a>

<sub>🐳 應援圖來自 <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>。這項服務會依 GitHub Star 數自動提升大肥魚 README 應援圖的等級，也為自己的儲存庫加上一張吧</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="在愛發電支援我"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| 支付寶 | 微信支付 |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="支付寶收款碼" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="微信支付收款碼" height="320"> |

</div>
