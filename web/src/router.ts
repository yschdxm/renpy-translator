import { createRouter, createWebHistory } from 'vue-router'
import { useSessionStore } from './stores/session'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/overview' },
    { path: '/preferences', component: () => import('./pages/PreferencesPage.vue') },
    { path: '/backups', component: () => import('./pages/BackupsPage.vue') },
    { path: '/overview', component: () => import('./pages/OverviewPage.vue') },
    {
      path: '/project-language',
      component: () => import('./pages/ProjectLanguagePage.vue'),
      meta: { needsProject: true },
    },
    { path: '/schedule', component: () => import('./pages/SchedulePage.vue') },
    { path: '/projects', component: () => import('./pages/ProjectsPage.vue') },
    {
      path: '/names', component: () => import('./pages/NamesPage.vue'),
      meta: { needsProject: true },
    },
    {
      path: '/strings', component: () => import('./pages/TextsPage.vue'),
      props: { contentType: 'ui' }, meta: { needsProject: true },
    },
    {
      path: '/dialogue', component: () => import('./pages/TextsPage.vue'),
      props: { contentType: 'dialogue' }, meta: { needsProject: true },
    },
    {
      path: '/glossary', component: () => import('./pages/GlossaryPage.vue'),
      meta: { needsProject: true },
    },
    {
      path: '/story-graph',
      component: () => import('./pages/StoryGraphPage.vue'),
      meta: { needsProject: true },
    },
    {
      path: '/relations',
      component: () => import('./pages/RelationGraphPage.vue'),
      meta: { needsProject: true },
    },
    {
      path: '/font-config',
      component: () => import('./pages/FontConfigPage.vue'),
      meta: { needsProject: true },
    },
    {
      path: '/export', component: () => import('./pages/ExportPage.vue'),
      meta: { needsProject: true },
    },
    { path: '/settings', component: () => import('./pages/SettingsPage.vue') },
    { path: '/paths', component: () => import('./pages/PathsPage.vue') },
    { path: '/fonts', component: () => import('./pages/FontsPage.vue') },
    // 注意：不能用 /mcp——与后端 MCP 端点冲突（会 307 到 /mcp/ 协议端点）
    { path: '/mcp-access', component: () => import('./pages/McpPage.vue') },
    { path: '/prompts', component: () => import('./pages/PromptsPage.vue') },
    { path: '/usage', component: () => import('./pages/UsagePage.vue') },
    { path: '/logs', component: () => import('./pages/LogsPage.vue') },
    { path: '/diagnostics', redirect: '/usage' },
    { path: '/sponsor', component: () => import('./pages/SponsorPage.vue') },
    { path: '/api-logs', redirect: '/usage' },
  ],
})

// 无打开项目时，项目相关页面跳回项目管理；
// 「/」按有无项目分流：有项目 → 概览（下一步落点），无项目 → 项目库（首页）
router.beforeEach((to) => {
  const session = useSessionStore()
  if (to.path === '/' ) {
    return session.currentProject ? '/overview' : '/projects'
  }
  if (to.meta.needsProject && session.loaded && !session.currentProject) {
    return '/projects'
  }
  return true
})

// 前端重新构建后，旧页面里未访问过的路由 chunk（旧 hash）已不存在，
// 动态 import 404 会导致点击菜单无反应。检测到 chunk 加载失败时
// 整页刷新，拿到与新构建一致的 index.html 和 chunk。
router.onError((error) => {
  const msg = String(error?.message || error)
  if (msg.includes('dynamically imported module')
      || msg.includes('Importing a module script failed')
      || msg.includes('error loading dynamically imported module')
      || msg.includes('Failed to fetch')) {
    window.location.reload()
  }
})

export default router
