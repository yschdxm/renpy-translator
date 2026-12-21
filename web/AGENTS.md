# 前端约定

- 新增列表页先参考 TextsPage、GlossaryPage。复用 PageShell 的头部、唯一滚动区与底部分页，工具栏用 PageToolbar，分页用 Pager。图谱和编辑器的特殊布局需说明原因。
- 颜色和尺寸先查 src/theme、src/styles/global.css 与 Naive UI 主题。公共规则集中维护。只将页面独有的布局留在 scoped 样式中，避免复制控件样式和硬编码主题色。
- 复用 useJobTask、JobProgressDialog、ErrorCard 和统一的请求客户端。处理加载、空状态、失败、取消和部分完成。确认框、抽屉和模态框禁用遮罩误关，危险操作需显示实际作用范围。
- 在 web 目录运行 npm test 和 npm run build。新增列表页应补充 web/tests 中的行为测试，并在 scripts/layout-check.mjs 添加真实列表场景。检查深浅主题、键盘、末行和分页可见性。准备隔离服务后运行 npm run check:layout -- http://127.0.0.1:7900，按服务端口调整。

## 组件和样式选择

| 场景 | 首选 | 约束 |
|---|---|---|
| 页面框架 | PageShell、PageToolbar、PageHeader | 工具栏允许换行，列表滚动限于 body，分页放 foot |
| 筛选 | ListSearch、NSelect、NRadioGroup | 输入即搜由页面防抖。显式搜索用 explicit 和 submit，重置页码和过期选择 |
| 表格 | NDataTable、Pager | 受控页从 1 起，后端从 0 起。空态用 NEmpty，加载与失败分别呈现 |
| 操作 | NButton、PersistentConfirm | 每组优先一个主操作，普通按钮用 small，危险操作确认实际范围 |
| 编辑 | NModal、NDrawer | mask-closable 为 false，保留未保存内容，提供键盘可到达的取消入口 |
| 任务 | useJobTask、JobProgressDialog、ErrorCard | 复用统一失败入口和错误编号，重试交给 jobReissue |
| 主题 | src/theme/tokens.ts、styles/global.css | 文字使用 rt-t1 至 rt-t3 与状态色，说明用 rt-fs12、rt-fs13，正文 rt-fs14。间距用 --rt-space-2/3/4，圆角用 --rt-radius-sm/md |

## 逐页核对

下表按页面文件登记直接使用的组件。嵌套组件负责的操作留在对应模块，避免重复包一层。空状态用 NEmpty 或表格 render-empty，错误经公共客户端、全局异常上报或任务卡片。图谱、表单和只读介绍页不强制添加分页与搜索。

| 页面 | 已采用的布局或组件 | 本次处理和例外 |
|---|---|---|
| TextsPage | PageShell、PageToolbar、NDataTable、Pager | 复用 ListSearch、筛选间距、说明字号。保留角色筛选、选区、上下文和编辑器 |
| GlossaryPage | 同上 | 显式搜索、翻页和新增术语弹窗进入真实浏览器验收 |
| NamesPage | 同上 | 共用搜索、间距和字号，保留状态筛选、人名操作与审查工作区 |
| ProjectsPage | PageShell、PageToolbar、NModal | 统一说明字号，保留项目卡片和导入向导 |
| OverviewPage | PageShell、NEmpty、NModal | 已复用骨架，保留统计和跳转卡片 |
| ExportPage | PageShell、PageToolbar | 统一字号，导出参数和进度保持独立 |
| BackupsPage | PageShell、NEmpty、NModal | 已复用，保留备份列表和恢复确认 |
| PathsPage | PageShell、NInput、NModal | 统一说明字号，保留目录选择 |
| SettingsPage | PageShell、NEmpty、NModal | 统一字号，保留模型参数表单 |
| PreferencesPage | PageShell、LogSettings | 独立展示应用日志状态与临时开关 |
| DiagnosticsPage | PageShell、PageToolbar、NEmpty | 复用骨架，保留调用时间线及按需加载的双栏详情 |
| SchedulePage | PageShell、NDataTable、NModal | 统一字号，保留任务周期和范围编辑 |
| McpPage | PageShell、NInput | 统一字号，保留连接配置 |
| PromptsPage | PageShell、PageToolbar、NEmpty | 统一字号，保留模板编辑器 |
| FontConfigPage | PageShell、NEmpty | 统一字号，保留字体映射 |
| FontsPage | PageShell、NEmpty、NModal | 统一字号，字体预览使用实际字体 |
| StoryGraphPage | PageShell、NDrawer、NModal | 统一控件说明字号，画布坐标和缩放独立 |
| RelationGraphPage | 同上 | 统一控件说明字号，保留关系编辑 |
| SponsorPage | PageShell、NButton | 已复用，只读说明 |
| PlaceholderPage | NEmpty | 无交互的占位组件，沿用外层布局 |

在仓库根执行 uv run python scripts/smoke.py --layout 自动创建合成项目。检查字符串、对话、术语和人名在三档窗口下的末行、工具栏、分页和状态栏。浏览器未安装或没有数据均应失败。Windows 默认使用 Edge，Linux 用 web 目录中 npx --no-install playwright-core install --with-deps chromium 安装浏览器。
