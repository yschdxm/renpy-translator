<div align="center">

<img src=".github/assets/logo.png" width="96" height="96" alt="Ren'Py 游戏翻译工具 Logo">

# Ren'Py 游戏翻译工具

**面向视觉小说汉化的一站式 AI 翻译工作台**
<br>
<sub>从导入游戏自动解包、角色画像上下文精翻、版本无痛继承，到编译自愈一键出包</sub>

<br>

[![最新版本](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=%E7%89%88%E6%9C%AC)](https://github.com/yschdxm/renpy-translator/releases)
[![总下载量](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=%E4%B8%8B%E8%BD%BD%E9%87%8F)](https://github.com/yschdxm/renpy-translator/releases)
[![支持平台](https://img.shields.io/badge/%E5%B9%B3%E5%8F%B0-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py 引擎](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](LICENSE)
[![爱发电](https://img.shields.io/badge/%E7%88%B1%E5%8F%91%E7%94%B5-%E8%AF%B7%E6%88%91%E5%96%9D%E6%9D%AF%E5%A5%B6%E8%8C%B6-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[直击痛点](#为什么需要它) · [核心能力](#核心能力一览) · [汉化流程](#五步完成汉化) · [快速下载](#快速开始) · [完整使用说明](docs/使用说明.md) · [开发与架构](#开发与技术架构) · [支持开发](#-支持开发)

<br>

[简体中文](README.md) · [English](docs/en/README.md) · [繁體中文](docs/zh-Hant/README.md) · [日本語](docs/ja/README.md) · [한국어](docs/ko/README.md) · [Español](docs/es/README.md) · [Français](docs/fr/README.md) · [Deutsch](docs/de/README.md) · [Italiano](docs/it/README.md) · [Português](docs/pt/README.md) · [Nederlands](docs/nl/README.md)

[Svenska](docs/sv/README.md) · [Dansk](docs/da/README.md) · [Norsk](docs/no/README.md) · [Suomi](docs/fi/README.md) · [Polski](docs/pl/README.md) · [Čeština](docs/cs/README.md) · [Română](docs/ro/README.md) · [Magyar](docs/hu/README.md) · [Türkçe](docs/tr/README.md) · [Ελληνικά](docs/el/README.md)

[Русский](docs/ru/README.md) · [Українська](docs/uk/README.md) · [Български](docs/bg/README.md) · [Српски](docs/sr/README.md) · [العربية](docs/ar/README.md) · [فارسی](docs/fa/README.md) · [עברית](docs/he/README.md) · [اردو](docs/ur/README.md) · [हिन्दी](docs/hi/README.md) · [বাংলা](docs/bn/README.md)

[मराठी](docs/mr/README.md) · [தமிழ்](docs/ta/README.md) · [తెలుగు](docs/te/README.md) · [Tiếng Việt](docs/vi/README.md) · [Bahasa Indonesia](docs/id/README.md) · [Bahasa Melayu](docs/ms/README.md) · [Filipino](docs/fil/README.md) · [ไทย](docs/th/README.md) · [ខ្មែរ](docs/km/README.md) · [မြန်မာ](docs/my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/hero-showcase.webp">
  <img src=".github/assets/hero-showcase.webp" alt="Ren'Py 游戏翻译工具英雄镜头演示动画" width="100%">
</picture>

</div>

**导入**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**导出**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (实验性功能)

完整解压 Android ZIP，按 README.txt 安装 APK。首次启动时可选择分卷所在文件夹，或一次选中所有 .rtdata 文件。安装说明和应用内的分卷提示使用项目目标语言，系统文件选择器使用设备语言。

- **原结构 ZIP**　成功后替换同名文件。
- **按平台打包**　按批次保留各平台成品。

<br>

## 为什么需要它

用传统方式汉化一部 Ren'Py 视觉小说，往往 80% 的精力都消耗在**解包报错、机翻出戏、版本更新返工和导出闪退**上。本工具围绕汉化全链路的真实痛点重新设计：

| 传统 Ren'Py 汉化的噩梦 | Ren'Py 游戏翻译工具的解法 |
| :--- | :--- |
| **解包与环境地狱**<br>`.rpa` 打包、`.rpyc` 无源码、Ren'Py 7.x / 8.x SDK 版本不匹配 | **选择目录或拖入 zip 一键建项**：自动识别引擎版本、优先下载匹配的 SDK、自动解包与反编译，开箱即用 |
| **机翻割裂出戏**<br>人名乱翻、专有名词前后打架、所有角色说话一个味 | **上下文感知 AI 精翻**：一次调用同步完成人名译法 + 角色性格/口癖画像，术语表自动沉淀，按批精准注入（更省 Token） |
| **漏翻 & 导出崩引擎**<br>源码未包 `_()` 的按钮漏翻、裸 `%` 报错、写死英文字体显示方框 | **内嵌扫描 + 编译自愈出包**：本地扫描源码内嵌文本、可选 AI 审查、自动转义裸 `%` 与替换译文字体，导出时用 SDK 校验并尝试自动修复编译错误 |
| **游戏一更新，汉化全白干**<br>作者发布新版后，数万句旧译文难以迁移对齐 | **一键「更新版本」就地升级**：已有译文按原文精确继承，微改句子模糊预填并生成复核表，升级失败/取消自动回滚旧版 |
| **万句批翻耗神 / 关窗即断**<br>界面关了任务中断、半夜半价 API 没人守、难以交给 AI 助手操作 | **三端常驻 + 定时任务 + MCP 直连**：托盘/桌面/WebUI 独立后台运行，支持跨午夜定时批跑，可接入 Claude Code / Cursor 直接代操 |

---

## 核心能力一览

新建项目时可选择 41 个翻译目标，包括简体中文和繁体中文。每个项目固定一个目标，同一游戏可从原游戏备份分别创建多个译本。界面语言可跟随系统或手动切换，提示词按界面语言和项目目标加载相应规则，旧自定义模板首次使用时可核对后保留。

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset=".github/assets/bento-features.png">
    <img src=".github/assets/bento-features.png" alt="五大核心能力一览" width="100%">
  </picture>
</div>

<br>

### 剧情分支图 & 人物关系图谱（实验功能）

除了翻译与导出主流程，还附带两套面向大型视觉小说的辅助可视化视图：

- **剧情分支图**：静态解析游戏脚本（菜单选项、跳转、调用、动态跳变静态恢复），AI 为每个场景生成摘要；场景卡片附带缩略图与翻译进度着色（`绿=全译` / `黄=部分` / `灰=未译`），支持结局跳转、搜索自动展开命中路径、按文件过滤与增量更新。
- **人物关系图谱**：AI 通读台词推断角色阵营与关系网络（支持阵营筛选、共现边开关、手动增删改，AI 重算保留人工关系），角色卡展示立绘头像与关系列表。
- **引擎渲染（实验）**：缩略图与立绘默认由 Pillow 合成；开启后会运行游戏代码，请仅对可信游戏使用。程序改用游戏自身的 Ren'Py 引擎在沙盒中回放渲染，支持真实 ATL 动画、layeredimage 分层立绘与 CG。

> [!WARNING]
> **实验功能说明**：剧情分支图由脚本静态解析 + AI 摘要生成，人物关系图谱由 AI 从台词推断，**未经完整验证，不能保证与游戏实际剧情/人物关系完全一致**，仅供参考浏览，不影响翻译与导出主流程。
> 其中「引擎渲染」属于实验性中的实验性功能，深度定制初始化的游戏可能渲染失败或不完整（失败会明确报错，不静默回退；随时可关闭开关切回 Pillow 合成）。

<details>
<summary><b>📋 展开查看全部细分功能清单（项目管理 / 翻译精修 / AI 模型 / 任务诊断）</b></summary>

<br>

- **项目管理**
  - 从主页的项目库可以同时打开多个项目，每个项目都有独立的标签。切换标签即可在不同项目中工作。要并排查看两个项目，可将一个项目标签拖出窗口，或按 `Ctrl+Shift+M` 拆窗。按 `Ctrl+Shift+Alt+M` 可将当前标签移回主窗口。
  - 项目默认使用全局模型。在项目的「翻译模式」中可指定其他配置。删除已指定的配置后，须重新选择才能继续调用模型。
  - 把项目标签拖到另一个窗口的标签栏即可合并。副窗口的最后一个标签移走或关闭后，窗口会自动关闭。本机自动保存编辑草稿，点击“保存”后才会写入项目。
  - 更新、重命名或删除项目之前，请先保存修改并关闭该项目的标签。
  - 游戏目录或 zip 包一键建项，自动解包 `.rpa`、反编译 `.rpyc`（仅 rpyc-only 游戏需要 `unrpyc`）
  - Ren'Py 8.x / 7.x 双引擎自动检测并精确匹配 SDK（缺失时自动下载，无精确版本时退回同大版本并日志提示）
  - 自动检测游戏自带目标语言译本并弹窗提示处理，避免与 SDK 模板重复导入
  - 支持项目整包导出/导入，以及相同目标语言的项目间按原文匹配复用译文（冲突逐条对比）
- **人名翻译 + 人物分析**
  - 自动提取角色定义（含 `DynamicCharacter` 与玩家可改名占位符）
  - 能识别留空采用默认姓名的脚本时，译版会显示默认名的译文，保留玩家手动输入的名字。
  - 单次 AI 调用同时完成人名翻译 + 性格/说话风格/翻译建议分析；台词超长自动分段，按模型上下文窗口动态计算批量
- **字符串 / 对话精翻与校对**
  - 搜索、状态筛选（全部 / 未翻译 / 已翻译 / 失败）、分页、排序、按角色过滤
  - 多行编辑窗精修、筛选范围预览并批量替换、多选/行内一键清空回退未翻译
  - 单条 / 勾选项 / 本页 / 全部未译 / 当前筛选 / 指定角色等翻译范围，启动前确认、全程可随时停止
  - 三档翻译模式（深度全效果 / 轻量含术语、人名和建议 / 纯批量）一键切换 + 5 项细粒度上下文开关
  - 风格指南支持手写或 AI 从台词抽样生成；术语表支持可视化增删改、查看提取来源和按录入方式筛选
  - 内嵌文本提取支持追踪传给界面显示的固定文字，可结合源码上下文审查，确认后写入翻译表
- **游戏导出**
  - 一键填充对话/字符串译文、写入角色名 `translate python` 覆盖块、注入译文字体（含 `font_replacement_map`）与语言选择入口
  - 自动处理 Ren'Py `%` 格式化陷阱（裸 `%` 转义，`strftime`/`%(name)s` 保留）
  - 自动移除反编译产生的 `.rpy` 让成品包运行游戏原生字节码（旧版项目无备份时会明确提示使用 SDK 重编字节码）
- **AI 模型配置**
  - 支持 OpenAI 兼容接口和 Anthropic Messages 协议（DeepSeek、GPT、Claude、OpenRouter、OpenCode Go 等），多配置随时切换即时生效且不打断当前任务，支持「测试连接」
  - 思考模式三态开关（跟随默认 / 开启 / 关闭，兼容 DeepSeek V4、GLM、豆包等同形 thinking 参数）；温度留空即不发送
  - OpenCode Go（`opencode.ai`）自动注入稳定 `x-opencode-session` 会话头
  - 在偏好设置中打开「关于」或手动检查更新。应用也可在启动时自动检查 GitHub Releases 上的新版本。
- **任务系统与诊断**
  - 后台长任务会持久保存，并提供实时 SSE 日志。从主页侧栏打开任务中心，在标签栏切换主题。项目内有任务抽屉、状态栏和运行角标。刷新或重启后自动重连并回放日志。
  - 切回主页或关闭项目标签不会取消后台任务。
  - 进度条下的日志按时间记录阶段、批次和结果。与运行中任务冲突的新任务和普通修改都会被拒绝。模型翻译期间可以人工保存译文，但系统会拒绝批量清空相关译文等破坏性操作。请等原任务结束后再试。
  - 支持 15 种定时任务。「自动扫描内嵌文本」只在本地扫描，按规则筛选候选文本，不调用模型，无需确认。「校验原游戏备份」只检查目标项目已关联的备份。
  - 交互式任务可挂起等待人工确认（已有译本检测、内嵌复核），刷新页面后对话框自动重开
  - 翻译可在本批完成后停止或立即中止；重试仅补原任务可确认范围内的未完成项
  - 批量翻译对话或界面文本时，已建立的响应流断开后会自动重试。每个请求含首次最多尝试 3 次，可能重复计费。首包或空闲超时仍会停止任务。
  - 用量统计页可按模型、Token 类型和项目查看趋势，支持分时计价和历史费用重算，并可在请求日志中检查详情。应用日志支持按关键词、级别和模块筛选，默认保留 30 天
  - **主页 → 设置 → 用量统计 → 配额与预算 · 仅限本机** 预算预警仅作提醒。严格预算会阻止余额不足、缺少单价或未核实计费上界的请求。

</details>

---

## 五步完成汉化

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset=".github/assets/workflow-pipeline.png">
    <img src=".github/assets/workflow-pipeline.png" alt="五步汉化全自动工作流" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> 详细的界面导览、参数微调说明、内嵌文本复核流程与 MCP 客户端配置，请参阅完整图文版 [**《使用说明》**](docs/使用说明.md)。

---

## 快速开始

### 1. 下载安装

前往 [**Releases 页面**](https://github.com/yschdxm/renpy-translator/releases) 下载对应系统的安装包或便携版：

| 平台 | 推荐格式 | 说明 |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | 安装包免管理员权限、已内置反编译环境；便携版解压即用 |
| **macOS** | `*.dmg` | 原生 `.app` 封装（架构以发布包为准） |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | 提供 `x86_64` 与 `ARM64` 双架构 |

### 2. 三步上手

在「主页」管理项目、配置模型、查看用量和应用日志。

1. **启动应用**：运行后常驻系统托盘，右键托盘菜单可随时切换 `打开界面` / `用浏览器打开` / `退出服务`（WebUI 默认地址 `http://localhost:7861`）。 **偏好设置 → 局域网服务** · 默认关闭，启用后通过 HTTPS 访问。
   本机服务和局域网服务的首选端口分别默认为 7861 和 7862。如果首选端口已被占用或被系统保留，相应服务会自动选择空闲端口，并提示首选地址和实际使用的地址。配置保持不变，下次启动该服务时仍会先尝试原端口。
   请在偏好设置的「局域网服务」中查看实际的 HTTPS 地址。MCP 使用本机服务实际监听的端口。地址变化后，请从设置页一键复制新的 MCP 地址，并更新外部客户端中的 URL。
2. **配置 AI 模型**：进入「模型配置」添加服务商或自定义 OpenAI 兼容接口（DeepSeek、Claude、GPT、OpenRouter、OpenCode Go 等），核对上下文窗口和最大输出长度，点击「测试连接」后保存并激活。
3. **导入游戏开翻**：在「项目管理」中选择游戏目录、拖入 `.zip` 压缩包或使用原游戏备份，选择目标语言。建项时按需下载匹配的 Ren'Py SDK（也可在「路径配置」提前手动下载）。

<details>
<summary><b>📁 数据目录迁移与 rpyc-only 反编译依赖说明</b></summary>

<br>

#### 数据目录
- **便携版**：没有自定义路径且目录可写时，数据默认存放在可执行文件同级目录。升级前请核对实际路径，退出服务并另存完整备份。
- **安装版**：Windows 安装向导默认使用 `%LOCALAPPDATA%\renpy-translator`，安装向导与应用内「路径配置 → 数据目录」均可自定义，应用内迁移前请将备份放在新旧目录和安装目录之外；重复运行安装包会自动识别现有版本，支持**原路径原地更新**（沿用数据目录）或全新安装。安装时可手动选语言，首次默认跟随 Windows 显示语言，未匹配时使用英语。升级默认沿用上次选择，卸载使用安装时的语言。Windows 卸载默认保留数据。交互式卸载时可确认删除所示目录中的应用数据（含项目和本地备份）。静默卸载始终保留数据。

#### 反编译依赖（仅无源码的 rpyc-only 游戏需要）
- Windows 安装包和便携 ZIP 均随包提供 `unrpyc` 与 `python-embed`。只有检测到缺少对应源码的 `.rpyc` 时才会调用它们。
- 开发环境或缺少组件的旧版 Windows 便携包可下载 [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) 源码解压重命名为 `tools/unrpyc/`；冻结运行环境另需解压 [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) 至 `tools/python-embed/`。未配置时遇到 rpyc-only 游戏会在建项阶段明确提示安装方法。

</details>

---

## 开发与技术架构

开始贡献前请阅读 [开发入口](CONTRIBUTING.md)。其中包含隔离启动、目录职责、[前端与 UI](contributing/ui.md)、[测试矩阵](contributing/testing.md) 和 [提交与发版](contributing/delivery.md)。

**技术栈**：`FastAPI + SSE + SQLite (Python 3.12)` 后端 · `Vue 3 + TypeScript + Naive UI + Pinia` 前端 · `pywebview + pystray` 三端形态（系统托盘 / 桌面窗口 / 浏览器 WebUI）。

<details>
<summary><b>🛠️ 从源码运行与测试</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**运行模式**（WebUI 默认 `http://localhost:7861`，可通过环境变量 `PORT` 修改；改动前端后需在 `web/` 重新执行 `npm run build`）：

```bash
uv run python run.py              # 托盘模式（默认，自动开界面；开发时带日志控制台）
uv run python run.py --mode gui   # 仅桌面窗口（关窗即退，服务留后台）
uv run python run.py --mode web   # 仅打开浏览器
uv run python run.py --mode server # 前台服务（调试用）
uv run python run.py --mode stop  # 停止后台服务
```

**运行测试**：

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 跨平台打包与 CI 发布</b></summary>

<br>

PyInstaller 不支持交叉编译，GitHub Actions（`.github/workflows/build.yml`）在推送 `v*` tag 或手动触发时自动按平台矩阵构建：

```text
renpy-translator-setup-<ver>-windows.exe          Windows 安装包（Inno Setup）
renpy-translator-<ver>-windows-portable.zip       Windows 免安装版
renpy-translator-<ver>-macos.dmg                  macOS（.app 封装，架构以发布包为准）
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux 通用免安装（x86_64）
renpy-translator-<ver>-linux-aarch64.AppImage     Linux 通用免安装（ARM64）
renpy-translator-<ver>-linux-amd64.tar.gz         Linux 便携（x86_64）
renpy-translator-<ver>-linux-arm64.tar.gz         Linux 便携（ARM64）
```

> 版本号自动取自 tag（如推送 `v0.3.0` → `0.3.0`）；手动触发测试构建使用 `dev` 占位。

**本地构建（Windows）**

在干净的构建工作区准备 `staging/tools/unrpyc` 和 `staging/tools/python-embed`。不要在已有用户项目、配置或日志的便携目录上执行打包。先生成安装包，再为便携 ZIP 加入解析组件。完整的依赖准备和跨平台步骤见 [构建工作流](.github/workflows/build.yml)。

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linux 桌面窗口依赖**：`python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1`（`.deb` / `.rpm` 已声明自动安装；缺少桌面依赖时可使用前台服务和浏览器）。

</details>

<details>
<summary><b>🏗️ 核心设计、项目目录树与数据库表结构</b></summary>

<br>

#### 核心设计
- **前后端分离** · FastAPI REST + SSE. 每个窗口通过一条 SSE 连接实时显示任务进度和模型输出。重新连接后会补齐已保存的任务记录，不会因此重新发送模型请求。
- **托盘常驻**：服务、桌面窗口、浏览器均为独立进程，界面全关后台任务照常执行。
- **任务持久化**：任务与事件流落盘 `data/app.db`，刷新重连自动回放；相互冲突的任务不能同时执行；取消状态统一归一化（`cancelled` 不误标 `failed`）。
- **SQLite 隔离**：每项目独立 `project.db`，WAL 模式 + 实例级可重入锁串行化并发读写，译文逐条落库。
- **错误诊断**：界面提示错误，应用日志记录脱敏上下文，可按需导出诊断包。
- **数据根解析**：`rt_home` 优先级：`RT_HOME` → 平台指针 → 程序旁指针 → 可写的便携目录或平台数据目录。

#### 项目结构

```text
renpy-translator/
├── run.py                     # 统一入口（tray/gui/web/server/stop）
├── renpy-translator.spec      # PyInstaller 打包配置（含惰性加载清单注释）
├── installer/                 # Inno 脚本 / RPM spec / desktop / 图标生成
├── .github/workflows/         # 跨平台 CI 构建（冒烟含 health/deep 惰性依赖检查）
├── tests/                     # pytest 测试（导出愈合/批次重试/迁移预检）
├── server/                    # FastAPI 后端
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # 任务记录、进度推送、问答、取消和互斥
│   ├── mcp_service/           # MCP 接入层（Streamable HTTP @ /mcp + 精选/全量工具）
│   └── api/                   # REST 路由（session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system）
├── web/                       # Vue 3 + Vite + TS + Naive UI 前端
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # 纯逻辑核心（与 UI 无关）
│   ├── db/                    # 项目库（基础表、内容、角色、术语、内嵌文本、更新、图谱等仓库）
│   ├── database.py            # db 包门面（from db import ProjectDatabase）
│   ├── translator.py          # AI 翻译门面（批次/单条/人名/分析）
│   ├── llm_client.py          # OpenAI 兼容客户端（重试/错误分类）
│   ├── prompts.py / prompt_data.py   # prompt 模板与静态参考数据
│   ├── token_budget.py        # token 预算统一计算（批次/上下文/输出上限）
│   ├── translation_service.py # 翻译编排（分批/上下文/落库）
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # 剧情流静态解析（分支/场景/动态跳变恢复，实验功能）
│   ├── scene_builder.py / scene_composer.py   # 剧情图构建 / 场景缩略图 Pillow 合成
│   ├── render_sandbox.py      # Ren'Py 引擎渲染沙盒（实验性中的实验性）
│   ├── ai_screener.py         # 内嵌文本 AI 审查
│   ├── source_tree.py         # 源码树缓存（预筛/精判 IO 复用）
│   ├── embedded_strings.py    # 内嵌文本提取/标记
│   ├── rt_home.py             # 数据根解析
│   ├── proc_registry.py       # 子进程注册表（退出统一杀进程树，防孤儿进程）
│   ├── services/              # 业务服务层（建项/更新/导出/人名/内嵌/剧情图/关系图 + game_pipeline 公共编排）
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # 用户数据（不提交）
```

#### 数据库表结构

| 表 | 说明 |
| :--- | :--- |
| `project_meta` | 项目元数据（键值对） |
| `dialogues` | 对话翻译（含 label 归属） |
| `ui_texts` | UI 字符串翻译 |
| `characters` | 角色信息（人名 + 画像 + 台词数，以 `id` 为主键） |
| `glossary` | 术语表 |
| `embedded_candidates` | 内嵌文本候选（AI 判定持久化） |
| `story_nodes` / `story_edges` | 剧情图场景节点与跳转边（实验功能） |
| `story_scenes` / `story_scene_edges` | 场景卡片、缩略图候选与归属（实验功能） |
| `char_relations` / `char_avatars` | 人物关系与立绘头像（实验功能） |
| `data/app.db: jobs / job_events / settings` | 任务 / 事件流 / 全局设置 |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | 定时任务 / LLM 调用轨迹 / 每日用量 |

</details>

---

## 致谢、许可与合规声明

本项目基于 **MIT 许可** 发布（见 [LICENSE](LICENSE)）。特别感谢以下开源项目：

- **[Ren'Py](https://github.com/renpy/renpy)**（[官网](https://www.renpy.org/)）—— 本工具依赖其 SDK 生成翻译模板并作为导出游戏的运行引擎（MIT 为主、含部分 LGPL 组件，版权归 Tom Rothamel 及贡献者所有）。本工具不分发 SDK，由应用内引导用户从官网下载。
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** —— `.rpyc` 反编译器（MIT 许可，Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn），分发包内含其完整许可文本 `tools/unrpyc/LICENSE`。
- **Python Embeddable Package**（PSF 许可，`tools/python-embed/LICENSE.txt`）—— 仅随 Windows 分发包附带，用于冻结环境下的反编译子进程。

> [!CAUTION]
> **使用前请务必确认**：
> 1. 本工具仅供**学习、研究与个人使用**，请仅翻译自己拥有合法权利或已获原作者明确授权的游戏作品，切勿用于侵权分发或商业用途。
> 2. 翻译与版本升级操作前建议提前备份原始游戏文件。
> 3. 使用本工具即表示您已阅读并同意下方完整免责声明，并自行承担相关法律与使用责任。

<details>
<summary><b>📜 展开查看完整免责声明（9 条完整法律条款）</b></summary>

<br>

#### 1. 工具用途
本工具（Ren'Py 游戏翻译工具）仅供**学习、研究和个人使用**。本工具的设计目的是帮助用户翻译**自己拥有合法权利**的游戏作品，或**已获得原作者明确授权**的游戏作品。

#### 2. 用户责任
使用本工具的用户应：
- **遵守当地法律法规**：确保您的使用行为符合所在国家和地区的法律法规
- **尊重知识产权**：仅翻译您拥有合法权利或已获授权的游戏作品
- **获取合法授权**：在翻译任何游戏之前，请确保已获得原作者或版权持有人的明确授权
- **承担使用责任**：用户对使用本工具产生的一切后果承担全部责任

#### 3. 法律合规
请注意，不同国家和地区对以下内容有不同的法律规定：
- **版权法**：翻译权属于著作权的一部分，未经授权翻译可能构成侵权
- **内容法规**：各国对数字内容的传播有不同的规定
- **数字版权**：DMCA 等法律对数字内容有特殊规定
- **出口管制**：某些内容可能受出口管制法规限制

**用户有责任了解并遵守所在地区的相关法律法规。**

#### 4. 开发者免责
本工具的开发者：
- **不生产、不存储、不传播**任何游戏内容
- **不鼓励、不支持任何形式的侵权行为**
- **不对用户的使用行为承担任何法律责任**
- **不对因使用本工具造成的任何直接或间接损失承担责任**
- **保留随时修改、更新或终止本工具的权利**

#### 5. 版权声明
- Ren'Py 引擎版权归 [Tom Rothamel](https://www.renpy.org/) 所有
- 本工具仅为辅助翻译工具，不拥有任何游戏的版权
- 翻译后的游戏版权归原作者所有
- 用户应尊重原作者的知识产权和劳动成果

#### 6. 禁止行为
严禁将本工具用于：
- 未经授权翻译受版权保护的作品
- 分发未经授权的翻译作品
- 侵犯他人知识产权
- 传播违法内容
- 任何违法行为

#### 7. 免责条款
**本工具按“现状”提供，不作任何明示或暗示的保证。在任何情况下，开发者均不对以下情况承担责任：**
- 任何直接、间接、附带、特殊、惩罚性或后果性损害
- 因违反当地法律而产生的任何后果
- 因侵犯版权而产生的任何索赔

#### 8. 使用即表示同意
使用本工具即表示您：
- 已阅读、理解并同意本免责声明的所有条款
- 确认您所在地区允许使用本工具
- 承诺遵守所有适用的法律法规

#### 9. 法律适用
本免责声明的解释和执行应适用开发者所在地区的法律。任何争议应通过友好协商解决。

*最后提醒：请尊重游戏开发者的劳动成果，支持正版游戏；请遵守当地法律法规，尊重知识产权；本工具仅供学习研究，请勿用于商业用途。*

</details>

---

## 💝 支持开发

本工具免费、开源，使用第三方模型可能产生费用。如果它为你的汉化工作节省了大量时间，欢迎点一颗 **Star**，或通过下方方式请作者喝杯咖啡——你的每一份支持都会化作后续的功能更新与问题修复：

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="给个 Star 吧～" width="660">
</a>

<sub>🐳 应援图来自 <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a> —— 按 GitHub Star 数自动升档的大肥鱼 README 应援图服务，也给自己的仓库挂一条吧</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="在爱发电支持我"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| 支付宝 | 微信支付 |
| :---: | :---: |
| <img src="./.github/assets/alipay.png" alt="支付宝收款码" height="320"> | <img src="./.github/assets/wechat-pay.png" alt="微信支付收款码" height="320"> |

</div>
