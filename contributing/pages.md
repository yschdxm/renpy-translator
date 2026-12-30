# 页面组件清单

[前端与 UI 规范](ui.md) 给出选型规则。此处登记现有页面和例外，新增、迁移或删除页面时同步更新。

下表按页面文件登记直接使用的组件。嵌套组件负责的操作留在对应模块，避免重复包一层。空状态用 NEmpty 或表格 render-empty，错误经公共客户端、全局异常上报或任务卡片。图谱、表单和只读介绍页不强制添加分页与搜索。

| 页面 | 已采用的布局或组件 | 处理和例外 |
|---|---|---|
| WorkspaceShell | 标题栏、标签列表、项目选择器、项目文档容器 | 主文档承载主页，项目标签单独创建 Vue、Router 和 Pinia。拆窗交接要先保存草稿，再确认会话归属 |
| TranslationPage | PageShell、PageHeader、NCard、NSelect、TranslationOptions | 显式选择继承或绑定已有配置，和译文页共享参数编辑逻辑。密钥和供应商配置只在主页编辑 |
| JobsDrawer | 任务列表、详情和问答 | 主页和项目页的 /jobs 复用嵌入模式，保留任务进度弹窗。项目筛选在服务端分页前完成 |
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
| UsagePage | PageShell、PageToolbar、NModal | 用量趋势、分时计价、请求时间线和详情弹窗。本机可设置共享配额与预算并核对未结算费用 |
| LogsPage | PageShell、LogSettings、EventTimeline | 应用日志、详细日志开关与保留期限 |
| ProjectLanguagePage | PageShell、PageToolbar、ProjectLanguagePanel | 原文识别、纠正和翻译层预览 |
| SchedulePage | PageShell、NDataTable、NModal | 统一字号，保留任务周期和范围编辑 |
| McpPage | PageShell、NInput | 统一字号，保留连接配置 |
| PromptsPage | PageShell、PageToolbar、NEmpty | 主页编辑全局模板，项目标签仅编辑项目覆盖。分别保留编辑与恢复动作 |
| FontConfigPage | PageShell、NEmpty | 统一字号，保留字体映射 |
| FontsPage | PageShell、NEmpty、NModal | 统一字号，字体预览使用实际字体 |
| StoryGraphPage | PageShell、NDrawer、NModal | 统一控件说明字号，画布坐标和缩放独立 |
| RelationGraphPage | 同上 | 统一控件说明字号，保留关系编辑 |
| SponsorPage | PageShell、NButton | 已复用，只读说明 |
| PlaceholderPage | NEmpty | 无交互的占位组件，沿用外层布局 |

## 工作区回退

桌面启动前设置 `RT_NATIVE_FRAME=1` 可恢复系统边框。构建前端时设置 `VITE_RT_DISABLE_DETACH=1` 可关闭新拆窗，已拆出的项目仍可移回。单独设置 `VITE_RT_SINGLE_TAB=1` 可将每个窗口限制为一个项目标签，切换前先关闭原标签。两个构建开关可组合。回退前应确认任务和草稿状态，完成进行中的交接。单标签模式优先恢复活动项目，其余布局留待手工打开或解除限制后恢复。会话、写入校验和预算规则保持生效。
