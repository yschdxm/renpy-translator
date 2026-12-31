# 前端开发入口

先读根 [AGENTS.md](../AGENTS.md)，再按 [组件与 UI 规范](../contributing/ui.md) 和 [页面清单](../contributing/pages.md) 选择相邻实现。首次搭建见 [开发入口](../CONTRIBUTING.md)。

- 新页面放 `src/pages/*Page.vue`，在 `src/router.ts` 注册，按 `src/workspace.ts` 的 `globalRoutes`、`projectRoutes` 或现有共享入口核对归属、导航、激活刷新和帮助。跨页面状态归 `stores/`，可复用交互归 `composables/use*.ts`，纯计算归 `lib/`。
- 页面帮助按标题中的章节号读取 `docs/使用说明.md` 与 `docs/<locale>/guide.md`。每章使用 `## N. 标题`，保留 ASCII 编号。新增语言时同步根 README 的入口和同目录的本地化 README，在 `web/` 运行 `npm test -- tests/guide.spec.ts`。
- 列表参考 TextsPage 与 GlossaryPage。首选 PageShell、PageToolbar、PageHeader、ListSearch 和 Pager。头部与分页固定，仅 body 滚动。编辑器和图谱例外登记原因。
- 请求走 `src/api/client.ts`。`scopedUrl` 仅转换约定路径，新增接口要核对最终地址及全局或项目范围。已登记的写入丢失响应时查原操作回执，不自动重提。处理过期响应、空结果、未保存编辑、重复操作和取消。任务复用 useJobTask、JobProgressDialog 和 ErrorCard，用户重试任务只通过 `src/lib/jobMeta.ts` 的 `jobReissue`。
- 标签隐藏时保留草稿，前台刷新参考 `useWorkspaceVisible`。关闭、移窗、重连复用 `src/WorkspaceShell.vue` 和 `src/lib/workspaceDraft.ts` 的保存与冲突处理。工作区事件复用 `useJobStream` 和 jobs store，回放不得新建任务。
- 先查 `src/theme/tokens.ts`、`overrides.ts` 与 `styles/global.css`。控件一致性在主题或公共组件解决，页面独有布局才用 scoped 样式。遵守深浅主题、键盘、焦点和无障碍名称要求。弹窗禁止遮罩误关。
- 在 `web/` 执行 `npm run test:coverage` 和 `npm run build`。按[测试规范](../contributing/testing.md#本地复验)检查 V8 报告，行 ≥80%、分支 ≥75%，核心分支与变更行各 ≥90%。保留未执行页面，禁止靠读取源码或空挂载代替用户操作。组件用 `tests/*.spec.ts` 验证行为，窗口交接用 `scripts/workspace-check.mjs`，几何与页面交互用 `scripts/layout-check.mjs`，两项浏览器检查由隔离冒烟命令调度。回到根目录执行 `uv run --locked python scripts/smoke.py --layout`。新增列表同时扩展样本与场景，不能跳过缺数据的检查。
