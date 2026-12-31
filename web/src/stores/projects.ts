/** 项目列表 store：头部切换器与项目页共用 */
import { defineStore } from 'pinia'
import { api } from '../api/client'

export interface ProjectItem {
  project_id?: string
  generation?: number
  name: string
  game_dir: string
  total_dialogues: number
  translated_dialogues: number
  total_strings: number
  translated_strings: number
  updated_at: string
  progress_percent: number
  progress_text: string
  is_current: boolean
  /** 最近一次建项/更新/导出实际使用的 SDK 版本；空串表示没有记录 */
  sdk_version: string
  /** true 与游戏引擎版本一致；false 不一致；null 引擎版本不可靠或无 SDK */
  sdk_exact: boolean | null
}

export const useProjectsStore = defineStore('projects', {
  state: () => ({
    list: [] as ProjectItem[],
    version: 0,
  }),
  actions: {
    async refresh() {
      const version = ++this.version
      const previous = this.list
      const list = await api.get<ProjectItem[]>('/api/projects')
      // 启动导航和修复预检也会主动发布已核对身份的目录。
      if (version === this.version && previous === this.list) this.list = list
    },
  },
})
