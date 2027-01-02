# 测试与验收

## 新功能从什么测试开始

先写出角色、起始状态、操作、预期结果和禁止发生的副作用。新增功能至少验证一条成功路径和一条不合法或失败路径。修复缺陷先用最小样例复现。每项变更叠加下表对应行，缺少环境时记录剩余风险与复验条件。

| 变更 | 最低验证 | 参考位置 |
|---|---|---|
| 解析、提取、导入导出 | 空文件、重复输入、多语种、占位符、编码和往返读取。核对恢复后的内容与条数 | `tests/test_live_snapshot.py`、`tests/test_translation_editing.py` |
| 表结构、批量写入 | 全新库和旧库副本、重复打开、并发人工编辑、部分写入后抛错、回滚及重启恢复。核对未提交内容未泄漏 | `tests/test_job_resume.py`、`tests/test_character_db.py` |
| HTTP 或 MCP | 请求校验、无项目、权限与暴露范围、成功响应、错误码和前端兼容。验证敏感信息不进入响应、分享包或测试输出 | `tests/test_app_diagnostics.py`、`tests/test_api_log.py` |
| 后台与定时任务 | 重复点击、取消、部分成功、重启、重试范围和终态事件。核对原始 ID 集合、写入和调用次数，比较交互与定时入口 | `tests/test_scheduler.py`、`tests/test_task_boundaries.py` |
| 多项目与任务归属 | 两个项目、同项目两视图、同名重建和过期会话。核对编辑、调度与条目占用，其他项目无写入和额外模型请求 | `tests/test_workspaces.py`、`tests/test_workspace_regression_guards.py`、`tests/test_project_catalog.py`、`tests/test_job_edits.py` |
| 任务历史与操作权限 | 先按归属筛选再分页，区分当前代次与只读历史。核对问答、取消和恢复权限，只读历史可回放但不可取消或恢复 | `tests/test_workspace_jobs.py`、`tests/test_project_job_history.py` |
| 写入回执和上传 | 重复点击、响应丢失、同号异参、跨持有人、提交中断、许可复用和取消。核对持久化次数、暂存及原操作回执 | `tests/test_operations.py`、`web/tests/operations.spec.ts` |
| 草稿、移窗与重连 | 身份恢复时保留离线输入，迟到的旧修订不能复活已清除的草稿。交接提交与取消竞态、回执丢失、同端口实例变化时核对原稿和写权归属 | `tests/test_private_drafts.py`、`tests/test_workspace_transfers.py`、`tests/test_gui_windows.py`、`web/tests/workspace-recovery.spec.ts` |
| 任务事件和进度 | 隐藏与恢复、丢失或重复事件、游标缺口、未知总量、终态回放。能发现断线期间启动的任务，重连本身不创建任务或调用模型 | `tests/test_workspace_stream.py`、`tests/test_workspace_jobs.py`、`tests/test_job_progress.py`、`web/tests/workspace-jobs.spec.ts`、`web/tests/project-background-jobs.spec.ts` |
| 本机、局域网与 MCP | 端口被占、网卡失效、来源与权限拒绝、其他连接直接调用。核对本机敏感能力和会话隔离 | `tests/test_local_service.py`、`tests/test_lan_service.py`、`tests/test_mcp_scope.py` |
| 模型准入与结算 | 绑定变更、排队撤权或人工改译、两项目共享预算、断流重试、取消在途请求、跨期与崩溃恢复。验证失效请求零发送，核对实际尝试数、可释放与待核对金额 | `tests/test_model_admission.py`、`tests/test_production_quota.py`、`tests/test_quota_boundaries.py`、`tests/test_quota_waiting.py` |
| 翻译层与平台导出 | 同语言不同层、重复锚点、人工编辑保护。跨平台部分失败后仅重打失败目标，输入变化拒绝恢复，模型调用增量为零 | `tests/test_translation_publication.py`、`tests/test_translation_anchors.py`、`tests/test_layer_write_guards.py`、`tests/test_platform_jobs.py`、`tests/test_workspace_exports.py` |
| 界面语言与帮助 | 语言切换保留项目目标和草稿，核对各语言占位符、章节、链接和 RTL | `web/tests/i18n.spec.ts`、`web/tests/project-language-i18n.spec.ts`、`web/tests/locale-preferences.spec.ts`、`web/tests/uiconfig-prompts.spec.ts`、`web/tests/guide.spec.ts` |
| 提示词工作台 | 默认、全局、项目三层优先级，旧格式、冲突保存、双层恢复中途失败、草稿隔离、注释和固定标记、只读规则、离线请求及工具、历史与 JSON 往返 | `tests/test_prompt_workbench.py`、`tests/test_prompt_extras.py`、`tests/test_prompt_style.py`、`web/tests/uiconfig-prompts.spec.ts`、浏览器隔离样本 |
| 模型、提示词、预算 | 默认与自定义、术语和角色、静态前缀、标记保真。覆盖流式与非流式、兼容降级、401、429、截断、断流、解析缺项、取消和计量缺失 | `tests/test_translation_retry.py`、`tests/test_ai_audit_regressions.py`、`tests/test_prompts_golden.py`、`tests/test_usage_accounting.py` |
| 全部页面与弹窗 | 对照 router.ts 的实际入口，跳转别名只计一次。每页两套主题校验标题、操作、滚动与横向边界。至少打开新建、导入、模型、备份与定时任务表单并用 Esc 关闭。缓存页切换不能有残留弹层 | web/scripts/layout-check.mjs 中的 checkPageShell、checkPageForms 和 tests/uimisc-schedule.spec.ts |
| 快照和写入互斥 | 先后选择两个对象，颠倒返回顺序，验证旧成功、旧失败和收尾均不会串写。模拟读取失败后重试，断言没有额外模型或任务请求。相同控件连续点击两次，检查出站次数和范围 | web/tests/uigraph-*.spec.ts、web/tests/uiconfig-*.spec.ts、web/tests/uistate-stores.spec.ts、web/tests/uitext-*-texts-dialog.spec.ts |
| Vue 组件、页面、状态 | 断言可见状态、事件、请求参数和失败恢复。覆盖加载、空结果、错误、重复提交、失焦与过期响应。涉及列表补分页、筛选、选择和编辑保护 | `web/tests/diagnostics.spec.ts`、`web/tests/list-search.spec.ts` |
| 多选与付费预览 | 同时覆盖两种审查和两种修订。断言选中项、确认摘要、模型版本和实际请求次数。筛选、换页、修改草稿、停止与错误后不扩大范围。验证本页取消不影响其他页 | web/tests/name-switch.spec.ts、review-ai-auto.spec.ts、translation-quality.spec.ts、override-conflicts-dialog.spec.ts |
| 布局与交互 | 真浏览器验证深浅主题、三个尺寸、键盘、遮罩与焦点。测量末行、工具栏、分页和状态栏。新增列表同时更新种子、场景和预期数量 | `scripts/smoke.py`、`web/scripts/layout-check.mjs` |
| 启动、目录、依赖和打包 | 源码和受影响平台实包均验证首次启动、两级健康、重启、不可写目录、升级与回退。桌面系统交互另做原生验证 | `tests/test_rt_home.py`、[发版清单](delivery.md) |

**示例**。恢复任务测试中，原范围 100 条，已完成 80 条，手动补译 3 条，随后又导入 5 条。断言只处理原范围余下 17 条。重复点击不增加并发请求，语言或内容版本改变时不扩大范围，完成后再恢复的调用增量为零。

## 夹具与隔离

- pytest 使用 `tmp_path`、`sample_project` 和 `model_script`。需要多进程时传递独立 `RT_HOME`，模型只监听回环地址。测试不依赖个人账户、桌面配置、启动顺序或付费 API。
- 断言最终数据库、事件与模型请求，不只断言 HTTP 200。重复执行相同输入应得到相同结果。时间、异常和网络用可控夹具，等待可观察状态，避免固定睡眠。
- jsdom 负责组件逻辑。浏览器优先按角色、标签、可见文案定位。专用几何断言可用骨架类名。缺数据、超时、跳过和零场景必须失败。仅在合成项目使用 `--fixture`。
- CI 只保留覆盖率统计，禁止上传原始应用日志、数据库、真实模型正文、完整工作目录或未检查的截图。

## 本地复验

从根目录执行。后端可先用 `uv run --locked python -m pytest -q tests/test_job_resume.py`，组件可先用 `npm --prefix web test -- tests/diagnostics.spec.ts`。

先将 `RT_HOME` 指向专用临时目录，设置 `PYTHON_DOTENV_DISABLED=1`，确保测试进程不继承个人凭据或 `RT_LAN_*` 配置。使用 Python 3.12 和 Node 22。当前锁文件使用阿里云镜像。若默认索引不同，在当前进程设置 `UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple` 后执行 `uv sync --locked`，CI 已设置同一值。不要为消除索引差异重写锁文件。

```sh
uv sync --locked
npm --prefix web ci
uv run --locked python scripts/translation_baseline.py --catalog
uv run --locked python -m coverage run --branch --source=src,server -m pytest -q --tb=short
uv run --locked python -m coverage report --skip-covered
uv run --locked python -m coverage json -o coverage.json
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

提交后核对整个 PR。以下命令在 PowerShell 和 Bash 均可运行。示例使用已核实的目标跟踪引用 `origin/master`，目标不同或引用过期时替换为实际目标提交。先检查共同祖先和提交列表。预期有改动而列表为空时先排查基准，尤其不要在 `master` 上用本地 `master` 比较自身。门槛脚本比较基准与 `HEAD`，未提交的代码不在增量内。工作树变更后重新生成报告。

```sh
git merge-base HEAD origin/master
git log --oneline origin/master..HEAD
uv run --locked python scripts/coverage_gate.py backend coverage.json --base $(git merge-base HEAD origin/master)
uv run --locked python scripts/coverage_gate.py frontend web/coverage/coverage-final.json --base $(git merge-base HEAD origin/master)
```

- 后端行 / 分支至少 90% / 85%，前端至少 80% / 75%。两端各自的核心分支、变更新增可执行行均至少 90%。分子、分母累加后用整数比较，显示百分比会四舍五入。核心文件见 [CORE](../scripts/coverage_gate.py)，调整范围须在评审中解释业务边界并补充验证。
- 新增跨项目写入、窗口交接或模型出站路径时，复核核心清单和上方测试矩阵。对尚未纳入核心清单的高风险模块单列分支命中数和总数，先补异常场景再评估扩充清单。单列统计不替代现有门槛。
- PR 比较目标分支提交与合并结果，推送到 master 比较推送前后。标签、手动运行及新分支没有有效基准时只看全量和核心，新增行显示未提供基准。纯删除、文档或测试变更可能没有可计量的新增产品代码。不存在的基准、空报告、遗漏受控文件和映射不一致均应失败。
- 调试时先看失败场景、未命中的新增行与核心模块，再看分母和统计范围。API 测试优先使用 [真实应用夹具](../tests/live_app.py) 并核实重载后的持久化值。异步交互用可控请求顺序重现，参考 [跨页选区](../web/tests/uitext-texts-page.spec.ts) 和 [并发翻译](../tests/test_live_job_contract.py)。修复后先跑针对性场景再跑上述完整流程。
- 更改门槛脚本时额外执行 `uv run --locked python -m pytest -q tests/test_coverage_gate.py`。更改工作流时使用 `actionlint`。执行记录保存在本地 `notes/`。

涉及 MCP 的端到端流程另跑 `uv run --locked python tests/e2e_mcp_live.py`，该脚本不随 pytest 自动收集。桌面改动单列 `tests/test_gui_win32.py` 在当前平台实际执行和跳过的用例。它使用合成页面，仍需按改动验证实包窗口、文件拖放、跨屏缩放和重连。

Windows 默认使用 Edge。Linux 首次在 `web/` 运行 `npx --no-install playwright-core install --with-deps chromium`。打包复验给 smoke 命令追加 `--exe` 和待测程序的绝对路径。模型成本变更另跑 `uv run --locked python scripts/translation_baseline.py`。

## 模型缓存和成本

执行 `uv run --locked python scripts/translation_baseline.py --catalog` 检查全目录离线装配。用两份不同输入确认公共前缀停在首个差异，并对照真实构造函数或回环请求核对消息、角色和工具。此估算无法验证供应商命中或实际费用。更新黄金文件前逐条审查语义、解析字段和固定标记，禁止只为通过测试重录样例。

- 从相同游戏片段构造两批合成台词，替换条数、术语、人名、变量和前文。对比 SDK 实际发送的消息和工具，遇到第一处差异停止计算公共前缀。分别验证关闭术语提取和自定义模板，确认解析重试只包含缺失项。
- 运行 `uv run --locked python scripts/translation_baseline.py`，再执行 `uv run --locked python -m pytest -q tests/test_efficiency.py tests/test_prompt_cache.py tests/test_gemini_cache.py tests/test_trial_budget.py tests/test_live_settings.py tests/test_live_diagnostics.py tests/test_api_log.py tests/test_usage_accounting.py`。覆盖凭据切换、旧客户端省略字段、并发创建、取消、重启、零命中及缺失尾包。
- 在浏览器使用独立合成项目检查高级设置开关，保存并重载，核对每日用量与明细中的缓存读写和思考量。模拟 401 后恢复，验证已有人工译文不会被重新发送。
- 只有获得用户对具体配置和金额的授权才运行付费对照。先按最坏情况预留每次调用上限，服务端状态未知时保留预留。记录计价口径、样本范围与证据限制。没有报表或可信价格时仅报告已知值。

## 成品与引擎验收

下列命令在仓库根目录执行。Windows 解压验收会把受信任的本次构建放入临时目录，检查内置解释器和 unrpyc 能启动，再移除服务子进程的 `RT_HOME` 覆盖，验证数据和应用日志落到 exe 旁。命令中的路径按实际产物调整。

```powershell
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
uv run --locked python scripts/game_smoke.py --sdk 7.4.11 --interrupt
uv run --locked python scripts/game_smoke.py --sdk 8.5.3 --interrupt --compiled --exe dist/extracted/renpy-translator/renpy-translator.exe
```

- 两个 SDK 各自复验源码和成品。先在 `tools/renpy-<版本>-sdk` 准备对应 SDK。仅在临时副本运行合成脚本，从 SDK 复制测试所需的 SourceHanSansLite.ttf 到临时字体目录，不读取用户游戏。`--compiled` 让第二个文件只保留本次生成的编译产物，用于验证反编译。
- `--interrupt` 在回环模型收到首个请求后结束测试服务进程。重启后任务必须标为中断，手动校对一条，再按原任务 ID 恢复，只发送另一条。省略该参数验证 401 失败路径。最终解压并让引擎执行两个文件，逐行核对模型译文、人工译文及源文件完整性。
- web/scripts/layout-check.mjs 中 inspectWorkspace 拦截合成审查页与 AI 预览请求，分别检查 32 条跨页记录和第二页 2 条的实际请求键。checkQuality 验证修订草稿和禁止误提交。在隔离环境设置 RT_LAYOUT_SHOTS=1 可在 notes/ 查看合成截图。截图需人工核对层级、遮挡和对齐。
- `--layout` 先执行 `web/scripts/workspace-check.mjs` 校验双项目、深链、拆窗与合并，再由 `web/scripts/layout-check.mjs` 在合成项目中检查列表搜索、无结果、分页、编辑、取消和重载，以及诊断、偏好和其他页面入口。按交互所在层扩展相应脚本的行为断言，并为核心交互增加组件测试。禁止对日常项目传入浏览器脚本的 `--fixture`。

## 桌面与跨系统验收

先按上文创建隔离环境。只在有图形会话的测试机执行可见窗口检查。Linux 需要与运行 Python 对应的 PyGObject、GTK、WebKit 及桌面依赖。托管 Linux 任务用 `bash scripts/ci_desktop.sh` 包住命令，启动独立 X11 会话。本地保留原有显示以便观察。在 Windows 可用以下命令，替换为本次构建实际路径。

```powershell
uv run --locked python scripts/desktop_smoke.py --tray
uv run --locked python scripts/desktop_smoke.py --tray --exe dist/extracted/renpy-translator/renpy-translator.exe
```

- `--tray` 无参数启动待测程序，验证两级健康及本轮主窗写出的有效原生尺寸。测试结束时按本次进程树清理。它不能证明用户点击了系统托盘菜单。
- 可见窗口业务检查另起本仓库的 DesktopWindows 控制进程，直接加载指定实包服务提供的页面。输入不存在的项目名，再切回 sample，打开项目、开关任务抽屉，编辑一行对白并保存。关闭窗口、重启服务后查询实际项目，只有这一行可以出现新译文。控件由 WebView 内部驱动，发布包没有测试接口。窗口内部、浏览器布局和正常用户双击入口分列报告。
- 单独在原生桌面验证冷启动引导、文件选择、拖放、托盘退出、取消关闭、输入法、缩放、真实下载的系统安全提示。用旧库副本验证升级和回退，核对人工译文和用户数据。没有实体机时记录受阻的设备与步骤。

### 游戏跨系统运行

在可信构建机为每一批使用新目录。以下示例在 Windows 便携版生成两批。在 Linux 和 macOS 使用对应可执行文件，未提供反编译环境时去掉 `--compiled`。源码检查可省略 `--exe`。每条命令失败时先解决原因或另建批次，不复用残缺输出。

```powershell
foreach ($sdk in @('7.4.11', '8.5.3')) {
    uv run --locked python scripts/game_smoke.py --sdk $sdk --interrupt --compiled --exe dist/extracted/renpy-translator/renpy-translator.exe --output "notes/visual-win/$sdk"
    if ($LASTEXITCODE) { throw "导出失败 $sdk" }
    uv run --locked python scripts/game_player.py "notes/visual-win/$sdk" --host win --sdk $sdk
    if ($LASTEXITCODE) { throw "成品运行失败 $sdk" }
}
```

将同一批的 `batch.json`、`pc.zip`、`mac.zip` 原样移到其他目标机再执行第二条命令。`--host` 取导出主机的 win、linux、mac 或 arm，运行目标自动检测。只运行本次受信任的合成批次，摘要仅校验传递一致性。Windows、Linux x86_64 共用 PC ZIP，macOS 按 Info.plist 启动对应执行文件。Linux ARM64 验收翻译器，当前 PC 包不含 Linux ARM64 游戏运行库。

`--output` 自动包含 `--platforms`，固定使用简中样本。先对未翻译脚本作相同图形试跑。保留原有 dummy 快速核验，额外以正常显示驱动运行成品两次。测试内的定时动作推进菜单画面和两条台词、选择第二分支、存档并退出，再次打开读档。对照引擎实际收到的译文、非空且变化的画面及恢复的分支。图片只在临时目录比对。该检查不判定字形完整、实体输入、扬声器或显卡性能。系统启动授权和真实点击需另验。

### Android 专项

仅限本机已准备并获许可的工具链和指定的空闲测试设备。第一条命令可能下载构建工具，未获许可时应停在许可检查。整个过程不使用外部签名。第一次生成的私钥只留在临时根中，同一对 APK 可以复验升级。不要把 APK 或密钥加入仓库。

```sh
uv run --locked python scripts/game_smoke.py --sdk 8.5.3 --android-output notes/android-pair
uv run --locked python scripts/android_smoke.py notes/android-pair --serial TEST_DEVICE_SERIAL
```

第二条命令需要本机 adb，替换为测试模拟器或实体测试机的确切序列号。检查包摘要、专用随机包名和递增版本，发现同名应用就中止。它会安装、启动、覆盖升级这一对测试 APK，检查两次前台活动并保留测试应用。另验触屏、实际台词、字体、存读档和大包分卷，不能从前台状态推断这些结果。CI 不连接设备。

## 如何解释报告

- coverage.py 的 `--branch` 合并百分比包含语句与分支。分别看 JSON 中的 `percent_statements_covered` 和 `percent_branches_covered`。当前范围为 `src` 与 `server`，不含启动器、脚本、打包程序或独立进程。
- Vitest 统计 `web/src` 的 TS 和 Vue 文件，排除声明文件。页面没有可执行行时检查失败，避免读取源码文本的测试产生虚假的 100%。页面有执行行也不代表所有交互已覆盖。
- 本地浏览器与实包冒烟单独计数。模型为模拟服务，验证请求和恢复语义，无法推出真实缓存、成本、长时间并发稳定性或译文质量。不能用整体百分比替代高风险场景。
- 报告包含提交、平台、测试命令、成功和失败、跳过原因、未测路径、已知警告与回退办法。优先补足本次改动涉及的未覆盖分支，避免为提高指标删除断言或缩小统计范围。

依据 [Playwright 测试实践](https://playwright.dev/docs/best-practices)、[Vitest 覆盖率](https://vitest.dev/guide/coverage) 和 [coverage.py 分支度量](https://coverage.readthedocs.io/en/latest/branch.html)。

### 页面与弹窗的视觉复验

- 从工作区路由清单核对入口，并检查子弹窗、抽屉与程序式确认。使用相同窗口、语言、主题和合成数据逐个打开，按使用目的分组，将当前版本的同类页面或弹窗按同一比例横向排列。分别以顶部、底部为基准检查标题、筛选首项、正文边界、按钮次序与固定页脚。检查长内容滚动、空态和多选状态。同一页面的版本差异图仅补充说明变化。
- 记录实际控件路径、需构造的任务或错误状态和未触发项。通过模拟状态显示的弹窗单列，不代替真实请求路径。只截取合成内容，截图与临时脚本保留在本地 notes/。对布局偏差同时补充组件或浏览器回归断言。
