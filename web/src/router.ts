import './lib/workspaceNavigation'
import JobsDrawer from './components/JobsDrawer.vue'
import { createRouter, createWebHistory } from 'vue-router'

import { projectId, projectBase, globalRoutes, projectRoutes } from './workspace'

const router = createRouter({
  history: createWebHistory(projectBase || '/home'),
  routes: [
    { path: '/', redirect: () => projectId ? '/overview' : '/projects' },
    { path: '/preferences', component: () => import('./pages/PreferencesPage.vue') },
    { path: '/backups', component: () => import('./pages/BackupsPage.vue') },
    { path: '/translation', component: () => import('./pages/TranslationPage.vue') },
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
    { path: '/settings', redirect: '/models' },
    { path: '/jobs', component: JobsDrawer, props: { show:true, embedded:true } },
    { path: '/models', component: () => import('./pages/SettingsPage.vue') },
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
    { path: '/:pathMatch(.*)*', redirect: () => projectId ? '/overview' : '/projects' },
  ],
})

// A project route requires a bound document, even during initial navigation.
router.beforeEach((to) => {
  // Vue Router matches static records case-insensitively and accepts a trailing
  // slash. Use the matched record for authorization and for canonical links.
  const path = to.matched.at(-1)?.path ?? to.path
  if (projectId && globalRoutes.has(path)) {
    window.rtWorkspace?.home(router.resolve({path,query:to.query,hash:to.hash}).fullPath)
    return false
  }
  if (!projectId && projectRoutes.has(path)) return '/projects'
  if (path !== to.path && !path.includes(':')) return {path,query:to.query,hash:to.hash,replace:true}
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
