# 页面组件清单

[前端与 UI 规范](ui.md) 给出选型规则。此处登记现有页面和例外，新增、迁移或删除页面时同步更新。

下表按页面文件登记直接使用的组件。嵌套组件负责的操作留在对应模块，避免重复包一层。空状态用 NEmpty 或表格 render-empty，错误经公共客户端、全局异常上报或任务卡片。图谱、表单和只读介绍页不强制添加分页与搜索。

| 页面 | 已采用的布局或组件 | 处理和例外 |
|---|---|---|
| TextsPage | PageShell、PageToolbar、NDataTable、Pager | 复用 ListSearch、筛选间距、说明字号。保留角色筛选、选区、上下文和编辑器 |
| GlossaryPage | 同上 | 显式搜索、翻页和新增术语弹窗进入真实浏览器验收 |
| NamesPage | 同上 | 共用搜索、间距和字号，保留状态筛选、人名操作与审查工作区 |
| ProjectsPage | PageShell、PageToolbar、NModal | 统一说明字号，保留项目卡片和导入向导 |
| OverviewPage | PageShell、NEmpty、NModal | 已复用骨架，保留统计和跳转卡片 |
| ExportPage | PageShell、PageToolbar、NCard、NForm、ProgressLine、PersistentConfirm | 双栏展示导出设置、检查和成品预览，窄窗改为单栏。任务复用 useJobTask 和进度弹窗 |
| BackupsPage | PageShell、NEmpty、NModal | 已复用，保留备份列表和恢复确认 |
| PathsPage | PageShell、NInput、NModal | 统一说明字号，保留目录选择 |
| SettingsPage | PageShell、NEmpty、NModal | 统一字号，保留模型参数表单 |
| PreferencesPage | PageShell、PreferencesForm | 软件语言、默认目标、设置向导和自动保存 |
| UsagePage | PageShell、PageToolbar、NModal | 用量趋势、分时计价、请求时间线和详情弹窗 |
| LogsPage | PageShell、LogSettings、EventTimeline | 应用日志、详细日志开关与保留期限 |
| ProjectLanguagePage | PageShell、PageToolbar、ProjectLanguagePanel | 原文识别、纠正和翻译层预览 |
| SchedulePage | PageShell、NDataTable、NModal | 统一字号，保留任务周期和范围编辑 |
| McpPage | PageShell、NInput | 统一字号，保留连接配置 |
| PromptsPage | PageShell、PageToolbar、NEmpty | 统一字号，保留模板编辑器 |
| FontConfigPage | PageShell、NEmpty | 统一字号，保留字体映射 |
| FontsPage | PageShell、NEmpty、NModal | 统一字号，字体预览使用实际字体 |
| StoryGraphPage | PageShell、NDrawer、NModal | 统一控件说明字号，画布坐标和缩放独立 |
| RelationGraphPage | 同上 | 统一控件说明字号，保留关系编辑 |
| SponsorPage | PageShell、NButton | 已复用，只读说明 |
| PlaceholderPage | NEmpty | 无交互的占位组件，沿用外层布局 |
