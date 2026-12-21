# 前端约定

- 新增列表页先参考 TextsPage、GlossaryPage。复用 PageShell 的头部、唯一滚动区与底部分页，工具栏用 PageToolbar，分页用 Pager。图谱和编辑器的特殊布局需说明原因。
- 颜色和尺寸先查 src/theme、src/styles/global.css 与 Naive UI 主题。公共规则集中维护。只将页面独有的布局留在 scoped 样式中，避免复制控件样式和硬编码主题色。
- 复用 useJobTask、JobProgressDialog、ErrorCard 和统一的请求客户端。处理加载、空状态、失败、取消和部分完成。确认框、抽屉和模态框禁用遮罩误关，危险操作需显示实际作用范围。
- 在 web 目录运行 npm test 和 npm run build。新增列表页应补充 web/tests 中的行为测试，并在 scripts/layout-check.mjs 添加真实列表场景。检查深浅主题、键盘、末行和分页可见性。准备隔离服务后运行 npm run check:layout -- http://127.0.0.1:7900，按服务端口调整。
