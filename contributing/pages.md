# 页面组件清单

[前端与 UI 规范](ui.md) 给出选型规则。此处登记现有页面和例外，新增、迁移或删除页面时同步更新。

路由表中的页面均使用 PageShell、PageToolbar 和 PageHeader。含手动刷新入口的页面统一使用 PageRefresh。下表列出各页的其他组件和行为。嵌套组件负责的操作留在对应模块，避免重复包一层。空状态用 NEmpty 或表格 render-empty，错误经公共客户端、全局异常上报或任务卡片。图谱、表单和只读介绍页不强制添加分页与搜索。

| 页面 | 已采用的布局或组件 | 处理和例外 |
|---|---|---|
| WorkspaceShell | 标题栏、标签列表、项目选择器、项目文档容器 | 主文档承载主页，项目标签单独创建 Vue、Router 和 Pinia。拆窗交接要先保存草稿，再确认会话归属 |
| TranslationPage | PageShell、PageToolbar、PageHeader、NCard、NSelect、TranslationOptions | 显式选择继承或绑定已有配置，和译文页共享参数编辑逻辑。密钥和供应商配置只在主页编辑 |
| JobsDrawer | PageShell、PageToolbar、PageRefresh、NDrawer | 主页和项目的 /jobs 共用嵌入模式，标题和刷新常驻。独立抽屉保留自己的标题。重试按任务 ID 互斥，只提交原任务编号 |
| TextsPage | PageShell、PageToolbar、NDataTable、Pager | 复用 ListSearch、SelectionActions、筛选间距、说明字号。保留角色筛选、选区、上下文和编辑器 |
| GlossaryPage | 同上 | 显式搜索、翻页和新增术语弹窗进入真实浏览器验收 |
| NamesPage | 同上 | 共用 ListSearch 与 SelectionActions，保留状态筛选、人名操作与审查工作区 |
| ProjectsPage | PageRefresh、UploadHistory、NModal | 刷新项目及项目包，防止同名旧目录覆盖新快照。重命名核对身份和代次，后台上传支持关窗继续 |
| OverviewPage | PageRefresh、NCard、NEmpty | 独立更新统计、检查结果和最近任务，失效的请求不能覆盖任务终态 |
| ExportPage | PageShell、PageToolbar、NCard、NForm、ProgressLine、PersistentConfirm | 双栏展示导出设置、检查和成品预览，窄窗改为单栏。任务复用 useJobTask 和进度弹窗 |
| BackupsPage | PageShell、PageToolbar、SelectionBar、NEmpty、NModal | 无分页，选择当前列表。筛选或排序后取消原选择，无选择时隐藏批量删除，删除前核对清单和数量 |
| PathsPage | PageRefresh、usePageLoad、PersistentConfirm | 当前路径更新仅同步未编辑的目录。手动清空的草稿保留，迁移中锁定关闭和重复提交 |
| SettingsPage | PageRefresh、usePageLoad、NForm | 供应商、地址、密钥或编辑对象改变立即作废在线模型列表。保存与连接测试互斥 |
| PreferencesPage | PreferencesForm、LanSettings | 偏好自动保存，首次读取失败可重试。重新运行向导受写入状态约束，离开清除临时密码 |
| UsagePage | PageShell、PageToolbar、NModal | 用量趋势、分时计价、请求时间线和详情弹窗。本机可设置共享配额与预算并核对未结算费用 |
| LogsPage | PageShell、LogSettings、EventTimeline | 应用日志、详细日志开关与保留期限 |
| ProjectLanguagePage | PageShell、PageToolbar、ProjectLanguagePanel | 原文识别、纠正和翻译层预览 |
| SchedulePage | PageRefresh、NDataTable、NModal | 静默轮询限可见页面。按行隔离执行、启用和删除，编辑时核对版本。停用时卸下弹窗，恢复表单草稿 |
| McpPage | PageRefresh、usePageLoad、NSwitch | 启用、模式与令牌操作互斥。读取失败后先重试再允许写入 |
| PromptsPage | PageShell、PageToolbar、NEmpty | 主页编辑全局模板，项目标签仅编辑项目覆盖。分别保留编辑与恢复动作 |
| FontConfigPage | PageRefresh、FontPreview | 预览和映射按版本加载。旧草稿先对照差异，保留主动放弃或重新应用入口 |
| FontsPage | PageRefresh、FontPreview、NModal | 多文件上传逐项反馈，引用中的字体二次确认，读写互斥 |
| StoryGraphPage | PageRefresh、NDrawer、NModal | 读取与构建分离，台词只显示当前节点结果。缩略图修改保留视口，失败保留选择 |
| RelationGraphPage | PageRefresh、NDrawer、NModal | 档案只显示当前角色结果。立绘、边编辑与生成分别核对操作，读取失败时不能发起 AI 生成 |
| SponsorPage | NCard、NButton | 只读支持信息，复用固定标题和正文，保留外链和离线回退 |
| PlaceholderPage | PageShell、PageToolbar、NEmpty | 未注册为独立路由，不计入页面验收数量 |

## 跨页面审查入口

| 入口 | 复用组件 | 范围和例外 |
|---|---|---|
| 人名关联审查、内嵌文本审查 | NameReviewDialog、EmbeddedWorkspace 共用 ReviewModal、ListSearch、SelectionBar、ReviewAI | 按页勾选或显式跨页全选。人名以 key 与指纹核对，仅译文命中按服务端返回的译文码点区间高亮，不创建原文位置。内嵌文本用候选 ID。已处理中的疑似新名单独撤销。应用提取始终确认全部待应用项 |
| 译文检查、修订同名冲突 | QualityCheck、OverrideConflictsDialog 共用 ReviewModal、DraftBatchBar、useDraftBatch | 已选可编辑条目逐条生成草稿。导出冲突保留单条快捷入口，条目译文和参考译名独立保存。质量列表每页 12 条，冲突列表每页 20 条 |
| 译文检查、修订同名冲突、提示词、用量计价与配额 | DiscardDraftDialog | 取消或 Esc 保留表单和待编辑内容。放弃后仅执行原定动作。提示词切换语言可保留当前草稿 |
| 名称建议、角色策略 | NameAdvice、NameRolePolicyWorkspace | 建议无分页，已过期建议可移除但不能应用。角色策略会影响同一角色整组，按策略预览和摘要确认 |
| 失败条目核验 | FailedBatchesDialog | 采用仅限本页非空译文，保留每条校验结果。批量重试按原任务标识恢复。编辑过的行禁止直接 AI 覆盖 |
| 跨项目导入 | ImportFromProjectDialog | 按直接匹配、冲突、疑似匹配分组。冲突保留互斥决策，疑似匹配默认不导入。提交绑定原始预览摘要 |

## 工作区回退

桌面启动前设置 `RT_NATIVE_FRAME=1` 可恢复系统边框。构建前端时设置 `VITE_RT_DISABLE_DETACH=1` 可关闭新拆窗，已拆出的项目仍可移回。单独设置 `VITE_RT_SINGLE_TAB=1` 可将每个窗口限制为一个项目标签，切换前先关闭原标签。两个构建开关可组合。回退前应确认任务和草稿状态，完成进行中的交接。单标签模式优先恢复活动项目，其余布局留待手工打开或解除限制后恢复。会话、写入校验和预算规则保持生效。
