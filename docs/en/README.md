<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Ren'Py Translator logo">

# Ren'Py Translator

**An all-in-one AI workspace for translating visual novels into Chinese**
<br>
<sub>Import and unpack games, translate with character profiles and context, carry work into new versions, and export with automatic compilation fixes</sub>

<br>

[![Latest version](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Latest%20version)](https://github.com/yschdxm/renpy-translator/releases)
[![Total downloads](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Total%20downloads)](https://github.com/yschdxm/renpy-translator/releases)
[![Supported platforms](https://img.shields.io/badge/Supported%20platforms-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py engine](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Support%20development-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Common problems](#why-use-it) · [Features](#features-at-a-glance) · [Translation workflow](#translate-into-chinese-in-five-steps) · [Download](#quick-start) · [Full user guide](guide.md) · [Development and architecture](#development-and-architecture) · [Support development](#-support-development)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animated demo of Ren'Py Translator" width="100%">
</picture>

</div>

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Extract the entire Android ZIP and follow README.txt to install the APK. On first launch, select the folder or all .rtdata files at once. The installation guide and in-app prompts for selecting parts use the project’s target language. The system file picker uses the device language.

- **Original layout ZIP**　A successful export replaces the file of the same name.
- **Build by platform**　Each batch keeps separate platform builds.

<br>

## Why use it?

When translating a Ren'Py visual novel into Chinese the traditional way, you can spend 80% of your effort on **unpacking errors, awkward machine translation, redoing work after updates, and crashes on export**. This tool tackles those problems throughout the translation process.

| Common problems in Ren'Py localization | How Ren'Py Translator helps |
| :--- | :--- |
| **Unpacking and setup**<br>Games packed in `.rpa`, `.rpyc` files without source, mismatched Ren'Py 7.x or 8.x SDKs | **Select a folder or drop a ZIP to create a project**. The app detects the engine version, looks for a matching SDK to download, unpacks the game, and decompiles scripts automatically. |
| **Inconsistent machine translation**<br>Names and terms vary between scenes and every character sounds the same | **AI translation with context**. A single call translates names and profiles personalities and speech habits. The glossary grows automatically, and only relevant entries are included in each batch to save tokens. |
| **Missing translations and engine crashes**<br>Buttons outside `_()` are missed, stray `%` signs cause errors, and hardcoded English fonts display boxes | **Embedded text scanning and compilation fixes**. Scan source locally, optionally request AI review, escape stray `%` signs, replace fonts, and use the SDK to check the export and try to fix compilation errors. |
| **Starting over after a game update**<br>Matching tens of thousands of translated lines to the new version is difficult | **Update the project in place**. Exact source matches inherit translations. Fuzzy matches prefill small edits and generate a review list. A failed or cancelled update rolls back to the previous version. |
| **Managing thousands of lines and keeping jobs running**<br>Closing a window interrupts work, off-peak API rates go unused, and delegating to an AI assistant is difficult | **Three interfaces, scheduled jobs, and direct MCP access**. The service runs independently of the tray, desktop, and web interfaces. Schedule batches across midnight or use Claude Code or Cursor to operate the app. |

---

## Features at a glance

Choose from 41 translation targets, including Simplified and Traditional Chinese. Each project has one fixed target. Create separate translations of the same game from the original backup. The interface can follow your system language or a manual choice. Prompts use the interface language and the rules for the project's target. Review existing custom templates on first use and keep them if desired.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Overview of five key features" width="100%">
  </picture>
</div>

<br>

### Story branches and character relationships (experimental)

Two additional views help you explore large visual novels alongside the translation and export workflow.

- **Story graph**. Static analysis reads menu choices, jumps, calls, and recoverable dynamic jumps. AI summarizes each scene. Cards show thumbnails and color-coded translation progress (`green=complete` / `yellow=partial` / `gray=untranslated`). Jump to endings, expand matching paths automatically in search, filter by file, and update incrementally.
- **Character relationship graph**. AI reads dialogue to infer groups and relationships. Filter by group, toggle co-occurrence edges, and add, edit, or remove relationships. AI recalculation keeps manual relationships. Character cards show portraits and relationship lists.
- **Engine rendering (experimental)**. Pillow normally composes thumbnails and portraits. Enabling engine rendering runs game code, so use it only for trusted games. The game’s own Ren'Py engine replays scenes in a sandbox with ATL animation, layeredimage sprites, and CGs.

> [!WARNING]
> **About these experimental features**. The story graph uses static script analysis and AI summaries. AI infers relationships from dialogue. **Neither view has been fully validated, and both may differ from the actual story or relationships.** Use them as references. They do not affect translation or export.
> Engine rendering is particularly experimental. Games with heavily customized initialization may fail to render or produce incomplete images. Failures are reported explicitly with no silent fallback. You can switch back to Pillow at any time.

<details>
<summary><b>📋 Show the complete feature list (projects, translation and review, AI models, task diagnostics)</b></summary>

<br>

- **Project management**
  - From the project library on Home, you can open several projects at once and work on each in a separate tab. To view two projects side by side, drag a project tab out of the window or press `Ctrl+Shift+M`. Press `Ctrl+Shift+Alt+M` to return the active tab to the main window.
  - Projects use the global model by default. Choose a different configuration under “Translation Mode” in the project. If you delete that configuration, select another before sending new requests.
  - Drag a project tab onto another window’s tab bar to move it there. A secondary window closes automatically when you move or close its last tab. Local drafts are saved automatically. Select Save to apply your edits to the project.
  - Before updating, renaming, or deleting a project, save your changes and close its tab.
  - Create a project from a game folder or ZIP. Automatically unpack `.rpa` and decompile `.rpyc` files (only games without source need `unrpyc`).
  - Detect Ren'Py 8.x and 7.x and match the SDK. Missing versions download automatically. When no exact match exists, the app uses the same major version and logs the substitution.
  - Detect existing translations in the target language and prompt for action to avoid importing duplicates with SDK templates.
  - Export and import full project packages. Reuse translations between projects with the same target by matching source text and comparing conflicts individually.
- **Name translation and character analysis**
  - Extract character definitions automatically, including `DynamicCharacter` and placeholders for names the player can change.
  - When the game’s default name for a blank input is detected, the translation applies only to that default. Names typed by the player stay as entered.
  - One AI call translates names and analyzes personality, speech style, and translation suggestions. Long dialogue is split automatically, and the model context window determines batch size.
- **String and dialogue translation and review**
  - Search, filter by status (all, untranslated, translated, failed), page through results, sort, and filter by character.
  - Edit multiple lines, preview and replace within a filter, or clear translations individually or in bulk to mark entries untranslated.
  - Translate a single item, a selection, a page, all untranslated entries, filtered results, or a specific character. Confirm before starting and stop at any time.
  - Switch between three modes (full context, lightweight with terms, names and suggestions, or batch only) and adjust five context switches.
  - Write a style guide or generate one with AI from dialogue samples. Add, edit and delete glossary entries. View the extraction source and filter by entry method.
  - Embedded text extraction can trace fixed strings passed to the UI for display. Review each string in its source context and confirm which ones to add to the translation table.
- **Game export**
  - Fill in dialogue and strings, write `translate python` overrides for character names, and inject translation fonts (including `font_replacement_map`) and a language selector.
  - Handle Ren'Py `%` formatting automatically. Escape stray `%` signs and preserve `strftime` and `%(name)s`.
  - Remove decompiled `.rpy` files so the exported game runs its original bytecode. Older projects without backups show a notice when the SDK must recompile bytecode.
- **AI model configuration**
  - Use OpenAI-compatible endpoints and protocols such as Anthropic Messages with DeepSeek, GPT, Claude, OpenRouter, OpenCode Go, and others. Switch configurations immediately without interrupting current jobs. Test connections in the app.
  - Choose default, on, or off for reasoning with models using compatible thinking parameters, including DeepSeek V4, GLM, and Doubao. Leave temperature blank to omit it.
  - OpenCode Go (`opencode.ai`) automatically receives a stable `x-opencode-session` header.
  - In Preferences, open About to see the app version or check GitHub Releases for updates. The app can also check silently at startup.
- **Tasks and diagnostics**
  - Long-running tasks persist in the background with live SSE logs. Open the Task center from the Home sidebar and switch themes on the tab bar. Projects have a task drawer, a status bar, and activity badges. The app reconnects and replays events after a refresh or restart.
  - Returning to Home or closing a project tab leaves background tasks running.
  - The log below the progress bar shows timestamps for stages, batches and results. The app rejects new tasks and ordinary edits that conflict with a running task. While the model translates, you can save translations manually. The app blocks destructive actions such as clearing those translations in bulk. Try again when the current task ends.
  - You can schedule 15 types of tasks. Automatic scanning for embedded text uses local rules only, makes no model calls and requires no confirmation. Backup verification checks only the original game backup already linked to the target project.
  - Interactive jobs can wait for confirmation when an existing translation is detected or embedded text needs review. Dialogs reopen on refresh.
  - Stop translation after the current batch or cancel immediately. Retries cover only unfinished entries within the original job’s verified scope.
  - If a response stream drops during batch translation of dialogue or UI text, the app retries automatically. Each request gets up to 3 attempts in total and may incur repeat charges. A timeout while waiting for the first response or further output still stops the task.
  - View usage trends by model, token type, and project. Configure time-based pricing, recalculate historical costs, and inspect request logs. Filter application logs by keyword, severity, and module. The default retention period is 30 days.
  - **Home → Settings → Usage → Quotas and budgets · Local access only** Budget warnings only notify you. A strict budget blocks requests if funds are insufficient, prices are missing, or the maximum charge is unverified.

</details>

---

## Translate into Chinese in five steps

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Automated five-step localization workflow" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> For a tour of the interface, fine-tuning, embedded text review, and MCP client setup, see the illustrated [**User guide**](guide.md).

---

## Quick start

### 1. Download and install

Visit the [**Releases page**](https://github.com/yschdxm/renpy-translator/releases) to download an installer or portable build for your system.

| Platform | Recommended format | Notes |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | The installer requires no administrator privileges and includes the decompiler environment. Extract the portable version and run it. |
| **macOS** | `*.dmg` | Native `.app` bundle. Check the release for the supported architecture. |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Both `x86_64` and `ARM64` are available. |

### 2. Get started in three steps

Use Home to manage projects, configure models, and check usage and application logs.

1. **Launch the app**. It runs in the system tray. Right-click the icon to select `Open interface`, `Open in browser`, or `Quit service`. The default web address is `http://localhost:7861`. **Preferences → LAN service** · Off by default. Connect over HTTPS when enabled.
   The local and LAN services default to ports 7861 and 7862, respectively. If the preferred port is in use or reserved by the system, the service automatically picks a free port and shows both the preferred and actual addresses. Your settings stay unchanged. The next time the service starts, it tries the preferred port first.
   Check Preferences → LAN service for the current HTTPS address. MCP uses the port the local service is actually listening on. If the address changes, copy the new MCP URL from Settings with one click and update it in your external clients.
2. **Configure an AI model**. In Models, add a provider or a custom OpenAI-compatible endpoint (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go, etc.). Check the context window and maximum output length, test the connection, save, and activate.
3. **Import and translate**. Under Project management, select a game folder, drop a `.zip`, or use an original game backup. Choose the target language. The matching Ren'Py SDK downloads as needed during project creation. You can also download it in advance under Paths.

<details>
<summary><b>📁 Moving data and decompiler dependencies for games with only rpyc files</b></summary>

<br>

#### Data folder
- **Portable build**. With no custom path and a writable folder, data is stored beside the executable. Before upgrading, check the actual path, stop the service, and save a separate full backup.
- **Installed build**. The Windows installer defaults to `%LOCALAPPDATA%\renpy-translator`. Customize it in the wizard or under Paths → Data folder. Before moving data, store backups outside both data folders and the installation folder. The installer detects the existing version and offers an **in-place update** using the current data folder or a fresh installation. You can choose the installer language. The first installation defaults to the Windows display language or English if unavailable. Upgrades default to your last choice, and the uninstaller uses the installation language. On Windows, uninstalling keeps your data by default. During interactive uninstall, you can confirm deletion of app data in the folder shown, including projects and local backups. Silent uninstall always keeps your data.

#### Decompiler dependencies (only for rpyc-only games without source)
- The Windows installer and portable ZIP include `unrpyc` and `python-embed`. They are used only when a `.rpyc` file lacks matching source code.
- For development or older Windows portable builds missing these components, download the source from [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4) and extract it as `tools/unrpyc/`. Frozen environments also need [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) extracted to `tools/python-embed/`. When these are missing, project creation explains how to install them for rpyc-only games.

</details>

---

## Development and architecture

Before contributing, read [Getting started with development](../../CONTRIBUTING.md) for isolated startup, folder responsibilities, [frontend and UI](../../contributing/ui.md), the [test matrix](../../contributing/testing.md), and [commits and releases](../../contributing/delivery.md).

**Technology stack**. Backend with `FastAPI + SSE + SQLite (Python 3.12)`, frontend with `Vue 3 + TypeScript + Naive UI + Pinia`, and `pywebview + pystray` for the tray, desktop window, and web interface.

<details>
<summary><b>🛠️ Run and test from source</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Run modes** (WebUI defaults to `http://localhost:7861`. Set `PORT` to change it. After frontend changes, run `npm run build` in `web/` again.)

```bash
uv run python run.py              # Tray mode (default, opens the UI automatically, with a log console in development)
uv run python run.py --mode gui   # Desktop window only (closing the window leaves the service running)
uv run python run.py --mode web   # Open the browser only
uv run python run.py --mode server # Foreground service for debugging
uv run python run.py --mode stop  # Stop the background service
```

**Run tests**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Cross-platform packaging and CI releases</b></summary>

<br>

PyInstaller does not support cross-compilation. GitHub Actions (`.github/workflows/build.yml`) builds a platform matrix on a `v*` tag push or a manual run.

```text
renpy-translator-setup-<ver>-windows.exe          Windows installer (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Portable Windows build
renpy-translator-<ver>-macos.dmg                  macOS (.app bundle, see the release for architecture)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Universal portable Linux build (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Universal portable Linux build (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Portable Linux archive (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Portable Linux archive (ARM64)
```

> Versions come from tags (for example, `v0.3.0` → `0.3.0`). Manual test builds use `dev`.

**Local build (Windows)**

Prepare `staging/tools/unrpyc` and `staging/tools/python-embed` in a clean workspace. Never package a portable folder containing user projects, settings, or logs. Build the installer first, then add the parsing components to the portable ZIP. See the [build workflow](../../.github/workflows/build.yml) for dependencies and cross-platform steps.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linux desktop dependencies**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (declared by the `.deb` and `.rpm` packages for automatic installation). Without desktop dependencies, run the foreground service and use a browser.

</details>

<details>
<summary><b>🏗️ Core design, project tree, and database schema</b></summary>

<br>

#### Core design
- **Separate frontend and backend** · FastAPI REST + SSE. Each window uses one SSE connection for live progress and model output. Reconnecting restores saved events without resending model requests.
- **Resident tray service**. The server, desktop window, and browser run in separate processes. Background tasks continue with all windows closed.
- **Persistent tasks**. Jobs and event streams are stored in `data/app.db` and replayed on reconnection. Conflicting tasks cannot run at the same time. Cancellations use `cancelled` consistently and are never mislabeled as `failed`.
- **SQLite isolation**. Each project has a separate `project.db` in WAL mode. An instance-level reentrant lock serializes concurrent reads and writes. Translations are saved entry by entry.
- **Diagnostics**. The interface reports errors. Application logs retain redacted context, and you can export diagnostic bundles as needed.
- **Data root resolution**. `rt_home` checks `RT_HOME`, the platform pointer, the pointer beside the app, and then a writable portable folder or the platform data folder.

#### Project structure

```text
renpy-translator/
├── run.py                     # Entry point (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller build configuration with lazy-loading notes
├── installer/                 # Inno scripts / RPM spec / desktop / icon generation
├── .github/workflows/         # Cross-platform CI builds with health/deep smoke checks for lazy dependencies
├── tests/                     # pytest tests for export repair, batch retries, and migration preflight
├── server/                    # FastAPI backend
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Job history, progress updates, prompts, cancellation and mutual exclusion
│   ├── mcp_service/           # MCP integration (Streamable HTTP @ /mcp, curated or full toolset)
│   └── api/                   # REST routes (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Vue 3 + Vite + TS + Naive UI frontend
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Core logic independent of the UI
│   ├── db/                    # Project database repositories for the schema, content, characters, terms, embedded text, updates, graphs, and more
│   ├── database.py            # Database package facade (from db import ProjectDatabase)
│   ├── translator.py          # AI translation facade (batch, individual entries, names, analysis)
│   ├── llm_client.py          # OpenAI-compatible client (retries and error classification)
│   ├── prompts.py / prompt_data.py   # Prompt templates and static reference data
│   ├── token_budget.py        # Shared token budgets for batches, context, and output limits
│   ├── translation_service.py # Translation orchestration (batching, context, persistence)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Static story flow analysis (branches, scenes, dynamic jump recovery, experimental)
│   ├── scene_builder.py / scene_composer.py   # Story graph construction and Pillow scene thumbnails
│   ├── render_sandbox.py      # Ren'Py engine rendering sandbox (highly experimental)
│   ├── ai_screener.py         # AI review of embedded text
│   ├── source_tree.py         # Source tree cache for shared screening and review I/O
│   ├── embedded_strings.py    # Embedded text extraction and marking
│   ├── rt_home.py             # Data root resolution
│   ├── proc_registry.py       # Child process registry (terminate process trees on exit to avoid orphans)
│   ├── services/              # Services for creation, updates, exports, names, embedded text, story and relationship graphs, and shared game_pipeline orchestration
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # User data (do not commit)
```

#### Database schema

| Table | Description |
| :--- | :--- |
| `project_meta` | Project metadata (key-value pairs) |
| `dialogues` | Dialogue translations and associated labels |
| `ui_texts` | UI string translations |
| `characters` | Character information (name, profile, line count, primary key `id`) |
| `glossary` | Glossary |
| `embedded_candidates` | Embedded text candidates with saved AI decisions |
| `story_nodes` / `story_edges` | Story graph scene nodes and jump edges (experimental) |
| `story_scenes` / `story_scene_edges` | Scene cards, thumbnail candidates, and associations (experimental) |
| `char_relations` / `char_avatars` | Character relationships and portraits (experimental) |
| `data/app.db: jobs / job_events / settings` | Jobs / event stream / global settings |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Scheduled tasks / LLM call records / daily usage |

</details>

---

## Acknowledgments, license, and compliance

This project is released under the **MIT License** (see [LICENSE](../../LICENSE)). Special thanks to these open-source projects.

- **[Ren'Py](https://github.com/renpy/renpy)** ([official website](https://www.renpy.org/)). This tool uses its SDK to generate translation templates and its engine to run exported games. Primarily MIT with some LGPL components, copyright Tom Rothamel and contributors. The SDK is not bundled. The app guides you to download it from the official site.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. A `.rpyc` decompiler (MIT, Copyright © 2012–2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). The full license is included in `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (PSF License, `tools/python-embed/LICENSE.txt`). Included only in Windows packages for the decompiler subprocess in frozen builds.

> [!CAUTION]
> **Before using this tool, please confirm the following**
> 1. This tool is for **learning, research, and personal use** only. Translate games only if you own the relevant rights or have explicit permission from the original creator. Do not use it for infringing distribution or commercial purposes.
> 2. Back up the original game files before translation and version upgrades.
> 3. By using this tool you acknowledge that you have read and agree to the full disclaimer below and accept the relevant legal and usage responsibilities.

<details>
<summary><b>📜 Show the full disclaimer (nine clauses)</b></summary>

<br>

#### 1. Purpose
This tool (Ren'Py Translator) is for **learning, research, and personal use** only. It helps users translate games for which they **legally own the rights** or **have explicit permission from the original creator**.

#### 2. User responsibilities
Users of this tool must
- **Follow local laws and regulations**. Ensure your use complies with the laws and regulations of your country or region.
- **Respect intellectual property**. Translate only games for which you hold the rights or have permission.
- **Obtain lawful authorization**. Before translating any game, obtain explicit permission from the original creator or copyright holder.
- **Accept responsibility**. Users bear full responsibility for all consequences arising from their use of this tool.

#### 3. Legal compliance
Laws and regulations vary by country and region.
- **Copyright law**. Translation rights are part of copyright. Unauthorized translation may infringe copyright.
- **Content regulations**. Rules governing distribution of digital content vary by country.
- **Digital copyright**. Laws such as the DMCA contain special provisions for digital content.
- **Export controls**. Certain content may be subject to export restrictions.

**Users are responsible for understanding and following applicable local laws and regulations.**

#### 4. Developer disclaimer
The developers of this tool
- **Do not produce, store, or distribute** any game content.
- **Do not encourage or support infringement in any form.**
- **Accept no legal responsibility for how users use the tool.**
- **Accept no responsibility for direct or indirect losses arising from use of the tool.**
- **Reserve the right to modify, update, or discontinue the tool at any time.**

#### 5. Copyright
- Copyright in the Ren'Py engine belongs to [Tom Rothamel](https://www.renpy.org/).
- This tool only assists translation and holds no copyright in any game.
- Copyright in translated games remains with the original authors.
- Users should respect the intellectual property and work of the original authors.

#### 6. Prohibited activities
Using this tool for the following is strictly prohibited.
- Translating copyrighted works without authorization
- Distributing unauthorized translations
- Infringing the intellectual property of others
- Distributing unlawful content
- Any illegal activity

#### 7. Disclaimer
**This tool is provided “as is” without any express or implied warranty. In no event shall the developers be liable for**
- Any direct, indirect, incidental, special, punitive, or consequential damages
- Any consequences of violating local laws and regulations
- Any claims arising from copyright infringement

#### 8. Acceptance through use
By using this tool, you
- Have read, understood, and agreed to all terms of this disclaimer
- Confirm that local laws permit use of this tool
- Agree to comply with all applicable laws and regulations

#### 9. Governing law
The laws of the developers’ jurisdiction govern the interpretation and enforcement of this disclaimer. Disputes should be settled through amicable negotiation.

*Please respect the work of game developers, support legitimate copies, obey local laws, and respect intellectual property. Use this tool only for learning and research, never for commercial purposes.*

</details>

---

## 💝 Support development

This tool is free and open source. Third-party models may charge for usage. If it saved you time translating a game, please leave a **Star** or buy the author a coffee below. Your support helps fund future features and bug fixes.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Give us a Star!" width="660">
</a>

<sub>🐳 The support graphic comes from <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, a plump whale that grows with your GitHub Star count. Add one to your own README too.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Support me on Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay QR code" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay QR code" height="320"> |

</div>
