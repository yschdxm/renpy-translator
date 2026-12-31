<script setup lang="ts">
import { tr } from '../i18n'
import { ref, watch } from 'vue'
import {
  NButton, NCollapse, NCollapseItem, NEmpty, NModal, NSpace,
  NSpin, NStatistic, NTable, NTag, NText, useMessage,
} from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'

interface UpdateReport {
  carried: number
  edited: number
  new: number
  still_untranslated: number
  obsolete: number
  review: number
  updated_at: string
}

interface ReviewRow {
  review_token: string
  id: number
  target_kind: string
  target_id: number
  new_original: string
  old_original: string
  old_translation: string
  ratio: number
  status: string
}

interface ObsoleteRow {
  id: number
  kind: string
  character: string
  original_text: string
  translated_text: string
}

const props = defineProps<{ projectName: string; projectId?: string; generation?: number }>()
const frame = (window.frameElement as HTMLIFrameElement | null)?.dataset
const show = defineModel<boolean>('show', { default: false })

const message = useMessage()
const loading = ref(false)
const report = ref<UpdateReport | null>(null)
const review = ref<ReviewRow[]>([])
const obsolete = ref<ObsoleteRow[]>([])
const acting = ref(0)  // 正在操作的复核行 id

let epoch = 0
let target = ''
async function load() {
  const current = ++epoch
  const expected = props.projectId || frame?.project
  const generation = props.generation || Number(frame?.generation)
  const query = new URLSearchParams()
  if (expected) query.set('project_id', expected)
  if (generation) query.set('generation', String(generation))
  target = ''
  acting.value = 0
  report.value = null
  review.value = []
  obsolete.value = []
  loading.value = true
  try {
    const data = await api.get<{
      project_id: string
      generation: number
      report: UpdateReport | null
      obsolete: ObsoleteRow[]
      review: ReviewRow[]
    }>(`/api/projects/${encodeURIComponent(props.projectName)}/update-report${query.size ? '?' + query : ''}`)
    if (epoch !== current) return
    if ((expected && data.project_id !== expected) || (generation && data.generation !== generation))
      throw Error(tr('项目已变化，请打开原项目并核对范围'))
    if (data.project_id && data.generation) target = '?' + new URLSearchParams({
      project_id: data.project_id, generation: String(data.generation) })
    report.value = data.report
    obsolete.value = data.obsolete
    review.value = data.review
  } catch (e) {
    if (epoch === current) toastError(message, e)
  } finally {
    if (epoch === current) loading.value = false
  }
}

watch([show, () => props.projectName, () => props.projectId, () => props.generation], ([visible]) => {
  if (visible) void load()
  else epoch++
}, { immediate: true })

async function reviewAction(row: ReviewRow, action: 'apply' | 'dismiss') {
  if (acting.value || !show.value || !review.value.includes(row) || row.status !== 'pending') return
  if (!target || !row.review_token) {
    message.warning(tr('项目已变化，请打开原项目并核对范围'))
    return
  }
  const current = epoch
  acting.value = row.id
  try {
    await api.post(
      `/api/projects/${encodeURIComponent(props.projectName)}/update-review/${row.id}${target}`,
      { action, review_token: row.review_token })
    if (epoch !== current) return
    row.status = action === 'apply' ? 'applied' : 'dismissed'
    if (action === 'apply') toastOk(message, tr('已应用旧译文'))
  } catch (e) {
    if (epoch === current) toastError(message, e)
  } finally {
    if (epoch === current) acting.value = 0
  }
}

function statusTag(status: string) {
  if (status === 'applied') return { type: 'success' as const, text: tr('已应用') }
  if (status === 'dismissed') return { type: 'default' as const, text: tr('已忽略') }
  return { type: 'warning' as const, text: tr('待复核') }
}

const pendingReview = () => review.value.filter((r) => r.status === 'pending')
</script>

<template>
  <n-modal class="rt-modal-wide rt-detail-modal" :mask-closable="false" v-model:show="show" preset="card" :title="`${tr('版本更新报告 — ')}${projectName}`"
          >
    <div class="modal-scroll">
    <n-spin :show="loading">
      <n-empty v-if="!loading && !report" :description="tr('该项目还没有执行过版本更新')" />
      <n-space v-else-if="report" vertical size="medium">
        <n-space>
          <n-statistic :label="tr('精确继承')" :value="report.carried" />
          <n-statistic :label="tr('微改自动继承')" :value="report.edited" />
          <n-statistic :label="tr('新增待翻译')" :value="report.new" />
          <n-statistic :label="tr('原本待翻译')" :value="report.still_untranslated" />
          <n-statistic :label="tr('失效旧译文')" :value="report.obsolete" />
        </n-space>
        <n-text depth="3" style="font-size: 12px">
          {{ tr('更新时间') }} {{ report.updated_at?.replace('T', ' ').slice(0, 19) }}
        </n-text>

        <!-- 微改复核：自动继承的留痕 + 待人工确认的近似句 -->
        <div v-if="review.length">
          <h3 style="margin: 0 0 8px">{{ tr('微改复核（') }}{{ pendingReview().length }} {{ tr('条待处理 / 共') }} {{ review.length }} {{ tr('条）') }}</h3>
          <n-table size="small" :bordered="false" single-line>
            <thead>
              <tr>
                <th style="width: 28%">{{ tr('新版原文') }}</th>
                <th style="width: 28%">{{ tr('旧版原文') }}</th>
                <th style="width: 24%">{{ tr('旧译文') }}</th>
                <th style="width: 8%">{{ tr('相似度') }}</th>
                <th style="width: 12%">{{ tr('操作') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in review" :key="r.id">
                <td>{{ r.new_original }}</td>
                <td>{{ r.old_original }}</td>
                <td>{{ r.old_translation }}</td>
                <td>{{ Math.round(r.ratio * 100) }}%</td>
                <td>
                  <n-space v-if="r.status === 'pending'" :size="4">
                    <n-button size="tiny" type="primary" :loading="acting === r.id"
                              @click="reviewAction(r, 'apply')">{{ tr('应用') }}</n-button>
                    <n-button size="tiny" quaternary :disabled="acting === r.id"
                              @click="reviewAction(r, 'dismiss')">{{ tr('忽略') }}</n-button>
                  </n-space>
                  <n-tag v-else size="small" :type="statusTag(r.status).type" :bordered="false">
                    {{ statusTag(r.status).text }}
                  </n-tag>
                </td>
              </tr>
            </tbody>
          </n-table>
        </div>

        <!-- 失效旧译文 -->
        <n-collapse v-if="obsolete.length">
          <n-collapse-item :title="`${tr('失效旧译文（')}${obsolete.length}${tr(' 条，新版游戏中已不存在）')}`" name="obsolete">
            <n-table size="small" :bordered="false" single-line>
              <thead>
                <tr>
                  <th style="width: 10%">{{ tr('类型') }}</th>
                  <th style="width: 12%">{{ tr('角色') }}</th>
                  <th style="width: 39%">{{ tr('原文') }}</th>
                  <th style="width: 39%">{{ tr('译文') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="o in obsolete" :key="o.id">
                  <td>{{ o.kind === 'dialogue' ? tr('对话') : tr('字符串') }}</td>
                  <td>{{ o.character }}</td>
                  <td>{{ o.original_text }}</td>
                  <td>{{ o.translated_text }}</td>
                </tr>
              </tbody>
            </n-table>
          </n-collapse-item>
        </n-collapse>
      </n-space>
    </n-spin>
    </div>
    <template #footer>
      <n-space justify="end">
        <n-button @click="show = false">{{ tr('关闭') }}</n-button>
      </n-space>
    </template>
  </n-modal>
</template>
