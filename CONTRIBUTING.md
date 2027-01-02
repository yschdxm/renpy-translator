# 开发入口

从一条 UI 字符串的翻译开始理解项目。`web/src/pages/TextsPage.vue` 发起请求，`server/api/texts.py` 校验输入，`server/tasks/texts.py` 创建任务，`src/translation_service.py` 组织翻译。模型响应经校验后写入项目库，进度经 SSE 返回界面。修改前先确定哪一层拥有目标行为。

## 启动一个隔离实例

使用 Python 3.12、uv 和 Node.js 22 的最新补丁版本。以下 PowerShell 命令在仓库根运行。建议使用单独终端。7861 是首选端口，已占用时服务会自动改用空闲端口。

```powershell
git status -sb
uv sync --locked
npm --prefix web ci
npm --prefix web run build
& {
    $ErrorActionPreference = 'Stop'
    $path = Join-Path ([IO.Path]::GetTempPath()) ("rt-dev-" + (New-Guid))
    $env:RT_HOME = (New-Item -ItemType Directory -Path $path -ErrorAction Stop).FullName
    $env:PYTHON_DOTENV_DISABLED = '1'
    $env:RT_LAN_ENABLED = 'false'
    uv run --locked python run.py --mode server
}
```

macOS 和 Linux 执行相同的依赖安装和构建命令，再用以下命令启动。

```sh
(
    RT_HOME=$(mktemp -d) || exit 1
    test -d "$RT_HOME" && test -w "$RT_HOME" || exit 1
    export RT_HOME PYTHON_DOTENV_DISABLED=1 RT_LAN_ENABLED=false
    uv run --locked python run.py --mode server
)
```

启动器在数据目录不可创建时可能回退到默认目录。临时目录创建失败时停止，不要单独重跑启动行。按启动输出的实际地址访问 `/api/health`，确认 `home` 指向临时目录后再打开根页面。

前端热更新在第二个终端运行 `npm --prefix web run dev`。Vite 默认向 7861 转发 `/api`，不会跟随回退端口。若不一致，直接使用已构建的服务页面，或先调整本地代理并核对代理后的健康响应。结束时在自己的前台服务按 Ctrl+C。切勿停掉用户已有服务。

`RT_HOME` 只隔离数据目录。禁用开关阻止 `run.py` 读取仓库旁的 `.env`，不会清除进程已有的环境变量。使用不带真实凭据及个人局域网配置的进程和合成项目。常规检查无需真实密钥、SDK 或游戏。反编译、引擎和安装包验证所需工具见 [README](README.md)。不要把未配置外部工具的结果计为引擎验收通过。

## 文件放在哪里

| 位置 | 职责与新增文件规则 |
|---|---|
| `run.py`、`renpy-translator.spec`、`installer/` | 启动、冻结打包、平台安装。新增资源同时验证源码路径和打包路径 |
| `server/api/`、`server/tasks/`、`server/jobs/` | HTTP 校验和响应、共用任务编排、生命周期与事件。业务路由在 `server/api/__init__.py` 分类，项目操作走 `include_scoped`。工作区、操作回执等独立路由见 `server/app.py` |
| `server/state.py`、`server/workspaces.py`、`server/appdb.py` | 应用资源、项目运行时与会话、应用级持久化。项目内容留在项目库，私有草稿由 `server/private_drafts.py` 单独管理 |
| `src/services/`、`src/db/` | 业务规则与仓库。Python 文件用 snake_case，按功能命名，避免把新逻辑塞入通用工具文件 |
| `web/src/` | 页面、组件、状态、接口和主题分层，详见 [前端入口](web/AGENTS.md) |
| `tests/test_*.py`、`web/tests/*.spec.ts` | pytest 与 Vitest。测试按行为或模块命名，公共合成样本放测试夹具 |
| `scripts/`、`web/scripts/` | 可重复执行的开发检查与浏览器脚本。提供帮助、确定退出码，输出到临时目录或忽略目录 |
| `docs/` | 用户手册、各语言 README 和配图。简体中文手册与 `<locale>/guide.md` 按编号提供软件内帮助 |
| `contributing/` | 需要版本控制的长期开发规范 |
| `notes/` | 仅本地保存开发临时文档、计划、审计与验收记录，已忽略，不随包发布 |
| `.github/workflows/` | 合并验证与跨平台打包发布。工作流变更一并维护本地复验方法 |

依赖变更使用 `uv add` 或在 `web/` 运行 `npm install`，同步提交对应清单与锁文件。不要编辑生成目录或提交 `config/`、`projects/`、`data/`、`logs/`、`exports/`、`dist/`、`staging/`、`tools/` 等本机内容。

## 完成第一个改动

以新增列表筛选为例，先写同一项目内不同筛选结果、空结果和分页的测试。确认服务端查询与批量操作使用一致的范围，再接入页面。测试换筛选后旧响应不会覆盖新结果，选择不会越界。涉及用户可见操作时更新使用说明。

继续查看 [后端](contributing/backend.md)、[前端与 UI](contributing/ui.md)、[测试矩阵](contributing/testing.md)、[提交与发版](contributing/delivery.md)。本地历史测量不能代替本次复验。
