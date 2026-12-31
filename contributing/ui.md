# Vue 组件与 UI 规范

适用于 `web/`，路径均相对该目录。先从 [页面清单](pages.md) 找具有相同行为的页面。一个页面承担一个明确任务，让用户能判断正在操作哪个项目、哪些条目、操作是否已生效。

## 代码归属与复用

| 变化 | 放置与契约 |
|---|---|
| 新路由 | `src/pages/FooPage.vue` 编排数据和业务。`src/router.ts` 注册后在 `src/workspace.ts` 核对主页专用、项目专用或共享入口。守卫按路由集合判断，仅填 `needsProject` 不生效，在 AppInner 和现有导航处核对入口、标题、帮助和返回行为。保留服务端 `/api`、`/mcp` 路径 |
| 通用界面 | `src/components/FooBar.vue`。优先 Naive UI 与已有封装。控件重复且语义一致时抽取，差异用类型化属性、事件和插槽表达。业务请求由页面提供 |
| 复用行为 | `src/composables/useFoo.ts` 管理响应式状态、事件和清理。无 Vue 依赖的计算、校验和映射放 `src/lib/` |
| 有跨页生命周期的数据 | 按领域使用 Pinia，参考 session、projects、jobs、uploads。主页与项目文档各有独立状态。切换标签保留原项目筛选、选区和草稿，重新绑定时隔离旧响应 |
| 数据交换 | 请求复用 `src/api/client.ts`，桌面能力经 `src/api/native.ts`。在边界定义可空字段和响应类型，为浏览器准备降级操作 |

使用 `<script setup lang="ts">` 和类型化 `defineProps`、`defineEmits`、`defineModel`。组件名 PascalCase，模板沿用仓库的 kebab-case。父层拥有受控状态，子组件只发出意图。避免复制 props 后双向 watch、直接修改传入对象或用多组布尔开关拼出不同业务页面。抽取时至少保留一个真实调用方和独立行为测试。

## 项目文档和草稿

- 主页路径以 `/home` 开头，项目深链使用 `/p/<project_id>`。`/jobs`、`/prompts` 可在两处打开。同步核对 `src/lib/workspaceNavigation.ts`、`src/lib/workspaceTransfer.ts` 和任务跳转。可分享链接只带允许的导航参数，禁止携带会话、许可或自动执行动作。
- 新增项目业务接口时对照 `scopedUrl` 与服务端 `include_scoped`，测试最终请求地址。全局资源仍走全局接口，下载和事件等直接访问也要核对范围。
- 标签隐藏不会自动触发 KeepAlive 停用。用 `useWorkspaceVisible` 控制前台刷新和实时活动订阅，隐藏文档仍处理关键摘要、问答和终态。工作区事件流握手、重连或出现缺口时，重新查询活跃任务和历史，已知任务按各自游标补查。
- 可恢复编辑复用 `src/lib/workspaceDraft.ts`。本机私有草稿按持有人、项目、代次、语言和资源隔离，保存时校验修订。局域网只保留浏览器会话草稿。禁止保存密钥和文件句柄。冲突或持久化失败时保留编辑和恢复入口，草稿保存不代表已写入项目。
- 新增项目草稿资源时核对 `../server/api/drafts.py` 白名单和 `legacyResources` 迁移范围。验证身份恢复后能找回离线输入，语言不同或修订冲突时不会覆盖已有草稿。
- UI 语言、翻译目标与项目翻译层分别验证。新增文案核对 `src/i18n/` 的语言包、变量、复数或单位和 RTL 布局。任务类型、错误码及阶段标识保持稳定。

## 选择页面骨架

| 场景 | 组合 | 验收重点 |
|---|---|---|
| 文本、术语、人名列表 | PageShell 的 `#head` 放 PageToolbar，`#title` 放 PageHeader，`#actions` 放操作，`#meta` 放状态。默认槽放筛选和表格，`#foot` 放 Pager | 单一纵向滚动区，末行完整可见。窄窗口工具栏换行，列过宽时只在表格区域横滚 |
| 设置与表单 | PageShell、PageHeader、NForm 或现有领域表单，采用 `.page-narrow` 等宽度规则 | 标签说明单位、默认值和影响范围。校验靠近字段，失败时保留输入和重试入口 |
| 长任务 | useJobTask、JobProgressDialog、任务中心、ErrorCard | 避免重复提交。开始、进度、取消中、部分成功和终态清晰可见，切页再回来能继续查看 |
| 详情、编辑和确认 | 短确认使用 PersistentConfirm，独立编辑用 NModal，需参照列表时用 NDrawer | 保留草稿与触发位置。危险操作写明对象、数量、可否恢复，确认按钮说明动作 |
| 图谱、诊断、代码预览 | 可用 `:padded="false"`，为画布、时间轴或编辑器分配独立视区 | 为缩放、键盘替代、加载、空数据和不可用状态提供出口，记录布局例外 |

**列表行为示例**。TextsPage 的 ListSearch 在输入后防抖加载，回车取消等待。GlossaryPage 使用 `explicit` 和 `@submit`。两者都要防止中文输入法选词触发提交。筛选、排序和页大小变化应重置页码、失效选择及任务预览。Pager 页码从 1 起，仅在服务端分页边界转为从 0 起。行键使用稳定 ID，禁止用数组下标关联编辑结果。批量按钮明确区分本页、选中、筛选范围与全部。

## 视觉与交互

- 主题值在 `src/theme/tokens.ts` 定义，`theme.ts` 映射 CSS 变量，`overrides.ts` 统一 Naive UI。多个页面相同的样式优先复用 `src/styles/global.css`。仅页面独有布局使用 `scoped`。不要靠全局深层选择器、固定负边距或任意高 z-index 修复单页问题。
- 正文用 `--rt-fs-md`，辅助信息用 `.rt-fs12`、`.rt-fs13`，强调区用 `.rt-fs16`。主次文字用 `.rt-t1` 至 `.rt-t3`。行内间距用 `--rt-space-2`，分组用 `--rt-space-3/4`，页面留白复用骨架，圆角用 `--rt-radius-sm` 或 `--rt-radius-md`。禁止为深浅主题各写一套裸色值。
- 同组最多一个实心主按钮。表格与工具栏默认 `small`，表单使用一致尺寸。次要操作用普通或轻量按钮，低频操作收进更多菜单。状态使用文字配合颜色，路径、长译文和模型名可查看完整内容。
- 优先原生按钮、链接和带标签的输入控件。图标按钮给可访问名称，提示文字不能代替表单标签。保留可见焦点。键盘可到达、触发、退出操作，焦点顺序跟随阅读顺序。
- NModal 和 NDrawer 显式设置 `:mask-closable="false"`，程序式确认设置 `maskClosable: false`。打开后焦点进入弹窗，Tab 与 Shift+Tab 在弹窗内循环，关闭后回到合理触发点。Esc 与取消走同一草稿保护流程，删除等操作优先聚焦安全选择。

## 状态与验收

首次加载给出进度，刷新时保留已显示数据。空项目、无匹配和请求失败使用不同文案与下一步。提交中防重复，失败恢复控件并保留输入，成功以后端结果更新。切换筛选、项目或快速点选详情时用 AbortSignal 或版本号阻止旧响应回填。KeepAlive 页面停用时停止轮询和事件监听，卸载时清理定时器。

测试应从可观察行为断言。组件测输入输出、状态变化和用户手势。浏览器测布局、焦点、遮挡和真实请求。以 `tests/diagnostics.spec.ts` 的乱序响应、`tests/list-search.spec.ts` 的输入法和 `scripts/layout-check.mjs` 的分页弹窗为例。新增列表在三档窗口分别验证浅色和深色。设计改动附合成数据截图，逐项说明短窗口、长文本、空态与失败态。仅有几何检查不能证明视觉一致性。

参考 [Vue 无障碍指南](https://vuejs.org/guide/best-practices/accessibility.html)、[WAI-ARIA 模态框模式](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/) 和 [Vue 测试指南](https://vuejs.org/guide/scaling-up/testing.html)。
