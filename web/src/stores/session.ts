import { tr } from '../i18n'
/** 会话 store：当前项目 + 统计 + 活跃任务 */
import { defineStore } from 'pinia'
import { api } from '../api/client'

export interface CountStat {
  total: number
  translated: number
  untranslated: number
}

export interface SessionStats {
  dialogue?: CountStat
  ui?: CountStat
  names?: CountStat
}

export const useSessionStore = defineStore('session', {
  state: () => ({
    currentProject: '' as string,
    hasTranslator: false,
    remote: false,
    localPicker: false,
    stats: {} as SessionStats,
    interruptedJobs: 0,
    projectVersion: '',
    projectUpdateNeeded: false,
    loaded: false,
  }),
  getters: {
    progressText(state): string {
      // 只显示有内容的类别；都没有则空
      const parts: string[] = []
      const d = state.stats.dialogue
      const u = state.stats.ui
      const n = state.stats.names
      if (d?.total) parts.push(`${tr('对话 ')}${d.translated}/${d.total}`)
      if (u?.total) parts.push(`${tr('字符串 ')}${u.translated}/${u.total}`)
      if (n?.total) parts.push(`${tr('人物 ')}${n.translated}/${n.total}`)
      return parts.length ? parts.join(' · ') : ''
    },
  },
  actions: {
    async refresh() {
      const data = await api.get<{
        current_project: string
        has_translator: boolean
        stats: SessionStats
        model_configured?: boolean
        remote?: boolean
        local_picker?: boolean
        interrupted_jobs?: number
        project_version: string
        project_update_needed: boolean
      }>('/api/session')
      this.currentProject = data.current_project
      this.remote = !!data.remote
      this.localPicker = !this.remote && !!data.local_picker
      this.hasTranslator = data.current_project ? data.has_translator : (data.model_configured ?? data.has_translator)
      this.stats = data.stats
      this.interruptedJobs = data.interrupted_jobs ?? 0
      this.projectVersion = data.project_version
      this.projectUpdateNeeded = data.project_update_needed
      this.loaded = true
    },
    async open(name: string) {
      const data = await api.post<{
        current_project: string
        has_translator: boolean
        stats: SessionStats
        project_version: string
        project_update_needed: boolean
      }>('/api/session/open', { name })
      this.currentProject = data.current_project
      this.hasTranslator = data.has_translator
      this.stats = data.stats
      this.projectVersion = data.project_version
      this.projectUpdateNeeded = data.project_update_needed
    },
    async close() {
      const result = await api.post<{ model_configured?: boolean }>('/api/session/close')
      this.currentProject = ''
      this.stats = {}
      this.projectVersion = ''
      this.projectUpdateNeeded = false
      this.hasTranslator = !!result.model_configured
    },
  },
})
