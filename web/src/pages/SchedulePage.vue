<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 定时任务：倒计时 / 时间点 / 时间段（循环独立设置），指定项目独立执行 */
import { computed, h, onActivated, onDeactivated, onMounted, reactive, ref, watch } from 'vue'
import {
  NButton, NCheckbox, NDataTable, NDatePicker, NDivider, NEmpty, NInput,
  NInputNumber, NModal, NRadioButton, NRadioGroup, NSelect,
  NSpace, NSwitch, NText, NTimePicker, useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { AddOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import { useProjectsStore } from '../stores/projects'
import { useJobsStore } from '../stores/jobs'
import {
  KIND_META, REPEAT_OPTIONS, defaultParams, kindLabel, type ParamKind,
  type ScheduleType,
} from '../lib/scheduledKinds'
import { usePageScroll } from '../composables/usePageScroll'
import { useWorkspaceVisible } from '../composables/useWorkspaceVisible'

interface SchedTask {
  id: string
  revision: number
  project_id: string
  target_available: boolean
  name: string
  kind: string
  project: string
  params: Record<string, unknown>
  schedule_type: ScheduleType
  schedule: Record<string, unknown>
  repeat_policy: 'once' | 'daily'
  enabled: boolean
  armed_at?: string
  last_job_id?: string
  last_status?: string
  last_fired_at?: string
  next_run_at?: string | null
}
const message = useMessage()
const projects = useProjectsStore()
const jobsStore = useJobsStore()

const tasks = ref<SchedTask[]>([])
const nowMs = ref(Date.now())
const failed = ref(false)
const listLoading = ref(false)
const visible = useWorkspaceVisible()
const active = ref(false)
let listVersion = 0
const saving = ref(false)
const starting = reactive(new Set<string>())
const changing = reactive(new Set<string>())

function unavailable(t: SchedTask) {
  return !t.project_id || t.target_available === false || !KIND_META[t.kind]
}

function busy(t: SchedTask) {
  return starting.has(t.id) || changing.has(t.id)
}

async function load(silent = false, refresh = false) {
  if (!active.value || !visible.value || (silent && listLoading.value)) return
  const version = ++listVersion
  if (!silent) listLoading.value = true
  try {
    const data = await api.get<{ tasks: SchedTask[] }>(refresh ? '/api/scheduled?refresh=true' : '/api/scheduled')
    if (version !== listVersion) return
    failed.value = false
    tasks.value = data.tasks
  } catch (e) {
    if (version !== listVersion) return
    failed.value = true
    if (!silent) toastError(message, e)
  } finally {
    if (version === listVersion) listLoading.value = false
  }
}

onMounted(() => { active.value = true })
onActivated(() => { active.value = true })
onDeactivated(() => { active.value = false })
let activationLoad: Promise<void> | undefined
// 切项目时主页只是隐藏，KeepAlive 不会失活。两个条件都满足时才刷新。
watch(() => active.value && visible.value, (shown, _, cleanup) => {
  if (!shown) return
  nowMs.value = Date.now()
  activationLoad = load()
  const ticker = window.setInterval(() => { nowMs.value = Date.now() }, 15000)
  const autoTimer = window.setInterval(() => { void load(true) }, 30000)
  cleanup(() => {
    window.clearInterval(ticker)
    window.clearInterval(autoTimer)
    activationLoad = undefined
    listVersion++
    listLoading.value = false
  })
}, { flush: 'sync' })
// 复用激活时的请求，列表更新后再恢复滚动位置。
usePageScroll(() => activationLoad)

function scheduleSummary(t: SchedTask): string {
  if (t.schedule_type === 'delay') {
    if (uiLocale.value !== 'zh-Hans') {
      const delay = new Intl.RelativeTimeFormat(uiLocale.value).format(Number(t.schedule.minutes), 'minute')
      return `${delay} (${tr('仅一次')})`
    }
    return `${t.schedule.minutes}${tr(' 分钟后（一次性）')}`
  }
  if (t.schedule_type === 'at') {
    const at = new Date(String(t.schedule.at))
    const hm = at.toLocaleTimeString(uiLocale.value, { hour: '2-digit', minute: '2-digit' })
    const daily = t.repeat_policy === 'daily'
    if (uiLocale.value === 'zh-Hans') return hm + (daily ? '（每天）' : '（一次性）')
    return `${hm} (${daily ? tr('每天') : tr('仅一次')})`
  }
  return `${t.repeat_policy === 'daily' ? tr('每天') : tr('今天')} ${t.schedule.start}–${t.schedule.end}`
}

function fmtNext(iso?: string | null): string {
  if (!iso) return '—'
  const t = Date.parse(iso)
  if (!Number.isFinite(t)) return '—'
  const diff = t - nowMs.value
  const abs = new Date(t).toLocaleString(uiLocale.value, {
    month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  })
  if (diff <= 0) return abs
  const m = Math.round(diff / 60000)
  if (uiLocale.value !== 'zh-Hans') {
    const relative = new Intl.RelativeTimeFormat(uiLocale.value)
    if (m < 60) return relative.format(m, 'minute')
    if (m < 1440) return abs
    return `${relative.format(Math.floor(m / 1440), 'day')} (${abs})`
  }
  if (m < 60) return `${m}${tr(' 分钟后')}`
  const hh = Math.floor(m / 60)
  if (hh < 24) return `${hh}${tr(' 小时 ')}${m % 60}${tr(' 分后')}`
  return `${Math.floor(hh / 24)}${tr(' 天后（')}${abs}）`
}
/** 「上次」列：保留自定义内容和项目名，只转换已知的调度器状态 */
function fmtLastStatus(raw?: string | null): string {
  const s = (raw || '').trim()
  if (!s) return '—'
  if (uiLocale.value !== 'zh-Hans') {
    if (s === '已触发' || s === '已发起执行') return tr('已触发')
    if (s === '已触发（无事可做）') return tr('已触发') + ' · ' + tr('无需处理')
    if (s === '没有需要翻译的条目') return tr('无需翻译')
    if (s === '未能发起（详见任务中心/上次状态）') return tr('启动失败') + ' · ' + tr('任务中心')
    if (s.startsWith('项目不存在: ')) return tr('项目不存在:') + ' ' + s.slice('项目不存在: '.length)
    const failure = /^(?:启动失败|人名数据准备失败|失败原因)[：:]\s*(.*)$/.exec(s)
    if (failure) return tr('启动失败') + ' · ' + tr(failure[1])
    if (s === '无法读取目标项目提示词配置') return tr('启动失败') + ' · ' + tr('提示词设置')
    return tr(s)
  }
  if (s.includes('已停用')) return s
  if (s.includes('失败') || s.includes('错误')) {
    return `${tr('失败：')}${s.length > 60 ? `${s.slice(0, 60)}…` : s}`
  }
  return s
}

const formVisible = ref(false)
const editingId = ref('')
const editingRevision = ref(0)
const form = reactive({
  name: '',
  kind: 'texts.translate-all.dialogue',
  project: '',
  projectId: '',
  generation: 0,
  params: {} as Record<string, unknown>,
  schedule_type: 'delay' as ScheduleType,
  repeat_policy: 'once' as 'once' | 'daily',
  delayMinutes: 30,
  delayUnit: 1,
  atTs: Date.now() + 3600_000,
  winStart: '01:00',
  winEnd: '05:00',
})

const paramKind = computed<ParamKind>(() => KIND_META[form.kind]?.paramKind ?? 'none')

function applyKindDefaults(kind: string) {
  form.kind = kind
  form.params = defaultParams(paramKind.value)
  if (paramKind.value === 'mode') form.params.mode = kind.split('.').pop()
  if (kind === 'texts.translate-all.ui') delete form.params.character
}

function selectProject(id: string) {
  const item = projects.list.find(p => p.project_id === id)
  form.projectId = item?.project_id || ''
  form.project = item?.name || ''
  form.generation = item?.generation || 0
}

function openCreate() {
  if (saving.value) return
  editingId.value = ''
  form.name = ''
  selectProject(projectOptions.value[0]?.value || '')
  applyKindDefaults('texts.translate-all.dialogue')
  form.schedule_type = 'delay'
  form.repeat_policy = 'once'
  form.delayMinutes = 30
  form.delayUnit = 1
  form.atTs = Date.now() + 3600_000
  form.winStart = '01:00'
  form.winEnd = '05:00'
  formVisible.value = true
}

function openEdit(t: SchedTask) {
  if (saving.value || busy(t) || unavailable(t)) return
  editingId.value = t.id
  editingRevision.value = t.revision
  form.projectId = t.project_id
  form.name = t.name
  form.kind = t.kind
  form.project = t.project
  form.params = { ...t.params }
  if (paramKind.value === 'mode') form.params.mode ??= t.kind.split('.').pop()
  form.schedule_type = t.schedule_type
  form.repeat_policy = t.repeat_policy
  if (t.schedule_type === 'delay') {
    form.delayMinutes = Number(t.schedule.minutes || 30)
    form.delayUnit = 1
  } else if (t.schedule_type === 'at') {
    form.atTs = Date.parse(String(t.schedule.at))
  } else {
    form.winStart = String(t.schedule.start || '01:00')
    form.winEnd = String(t.schedule.end || '05:00')
  }
  formVisible.value = true
}

function buildSchedule(): { type: ScheduleType; schedule: Record<string, unknown>; repeat: 'once' | 'daily' } {
  if (form.schedule_type === 'delay') {
    return { type: 'delay', schedule: { minutes: form.delayMinutes * form.delayUnit }, repeat: 'once' }
  }
  if (form.schedule_type === 'at') {
    return { type: 'at', schedule: { at: new Date(form.atTs).toISOString() },
             repeat: form.repeat_policy }
  }
  return { type: 'window', schedule: { start: form.winStart, end: form.winEnd },
           repeat: form.repeat_policy }
}

async function submitForm() {
  if (saving.value) return
  if (!form.name.trim()) {
    message.warning(tr('请填写任务名称'))
    return
  }
  if (!form.project || !form.projectId || (!editingId.value && !form.generation)) {
    message.warning(tr('请选择目标项目'))
    return
  }
  const { type, schedule, repeat } = buildSchedule()
  // 已过时间禁止设置/开启
  if (type === 'at') {
    const at = new Date(form.atTs).getTime()
    if (at <= Date.now() + 5000) {
      message.warning(tr('触发时间必须晚于当前时刻（已过的时间不能设置）'))
      return
    }
  }
  if (type === 'window' && repeat === 'once' && form.winStart < form.winEnd) {
    const [eh, em] = String(schedule.end).split(':').map(Number)
    const endToday = new Date()
    endToday.setHours(eh, em, 0, 0)
    if (endToday.getTime() <= Date.now()) {
      message.warning(tr('「仅一次」的时间段限今天：结束时间需晚于当前时刻'))
      return
    }
  }
  const payload: Record<string, unknown> = {
    name: form.name.trim(), params: form.params,
    schedule_type: type, schedule, repeat_policy: repeat,
  }
  // 每次改期 = 从保存时刻重新计时（delay/仅一次窗口的「今天」基准）
  if (type === 'delay' || (type === 'window' && repeat === 'once')) {
    payload.armed_at = new Date().toISOString()
  }
  saving.value = true
  try {
    if (editingId.value) {
      payload.revision = editingRevision.value
      await api.put(`/api/scheduled/${editingId.value}`, payload)
      toastOk(message, tr('定时任务已更新'))
    } else {
      await api.post('/api/scheduled', {
        kind: form.kind, project: form.project, project_id: form.projectId,
        generation: form.generation, ...payload,
      })
      toastOk(message, tr('定时任务已创建'))
    }
    formVisible.value = false
    await load()
  } catch (e) {
    toastError(message, e)
    await load(true)
  } finally {
    saving.value = false
  }
}

async function runNow(t: SchedTask) {
  if (busy(t) || unavailable(t)) return
  starting.add(t.id)
  try {
    const data = await jobsStore.prepare(() => api.post<{ job_id: string | null; message: string }>(
      `/api/scheduled/${t.id}/run-now?revision=${t.revision}`))
    if (data.job_id) jobsStore.track(data.job_id)
    message.info(uiLocale.value === 'zh-Hans' ? data.message : fmtLastStatus(data.message))
  } catch (e) {
    toastError(message, e)
  } finally {
    await load(true)
    starting.delete(t.id)
  }
}

async function removeTask(t: SchedTask) {
  if (busy(t)) return
  changing.add(t.id)
  try {
    await api.del(`/api/scheduled/${t.id}?revision=${t.revision}`)
    toastOk(message, tr('定时任务已删除'))
  } catch (e) {
    toastError(message, e)
  } finally {
    await load()
    changing.delete(t.id)
  }
}

async function toggleTask(t: SchedTask, v: boolean) {
  if (busy(t) || (v && unavailable(t))) return
  changing.add(t.id)
  try {
    // 重新启用 = 从现在重新计时（否则沿用旧 armed_at 会导致
    // 下次运行时间落在过去/错过，任务看起来永远不执行）
    const body: Record<string, unknown> = { enabled: v, revision: t.revision }
    if (v && t.schedule_type === 'delay') {
      body.armed_at = new Date().toISOString()
    }
    await api.put(`/api/scheduled/${t.id}`, body)
  } catch (e) {
    toastError(message, e)
  } finally {
    await load(true)
    changing.delete(t.id)
  }
}

const projectOptions = computed(() => {
  if (editingId.value) return [{ label: form.project, value: form.projectId }]
  return projects.list.flatMap(p => p.project_id && p.generation
    ? [{ label: p.name, value: p.project_id }] : [])
})
const kindOptions = computed(() =>
  Object.keys(KIND_META).map((k) => ({ label: kindLabel(k), value: k })))
const columns = computed<DataTableColumns<SchedTask>>(() => [
  { get title() { return tr('任务名') }, key: 'name', ellipsis: { tooltip: true } },
  { get title() { return tr('类型') }, key: 'kind', width: 130, render: (t) => kindLabel(t.kind) },
  { get title() { return tr('项目') }, key: 'project', width: 160, ellipsis: { tooltip: true } },
  { get title() { return tr('调度') }, key: 'schedule_type', width: 160, render: (t) => scheduleSummary(t) },
  { get title() { return tr('下次运行') }, key: 'next_run_at', width: 130,
    render: (t) => fmtNext(t.next_run_at) },
  { get title() { return tr('上次') }, key: 'last_status', width: 100, ellipsis: { tooltip: true },
    render: (t) => fmtLastStatus(t.last_status) },
  {
    get title() { return tr('启用') }, key: 'enabled', width: 60,
    render: (t) => h(NSwitch, {
      size: 'small', value: t.enabled, disabled: busy(t) || (!t.enabled && unavailable(t)),
      'onUpdate:value': (v: boolean) => toggleTask(t, v),
    }),
  },
  {
    get title() { return tr('操作') }, key: 'op', width: 150,
    render: (t) => h(NSpace, { size: 4 }, () => [
      h(NButton, { size: 'tiny', type: 'primary', quaternary: true,
                   disabled: busy(t) || unavailable(t), loading: starting.has(t.id),
                   onClick: () => runNow(t) }, () => tr('立即执行')),
      h(NButton, { size: 'tiny', quaternary: true,
                   disabled: busy(t) || unavailable(t), onClick: () => openEdit(t) }, () => tr('编辑')),
      h(PersistentConfirm, { key: t.revision, onPositiveClick: () => removeTask(t) }, {
        trigger: () => h(NButton, { size: 'tiny', type: 'error', disabled: busy(t), quaternary: true }, () => tr('删除')),
        default: () => tr('确定删除该定时任务？'),
      }),
    ]),
  },
])
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('定时任务')" help-section="15" />
        </template>
        <template #actions>
          <n-button size="small" type="primary" :render-icon="renderIcon(AddOutline)"
                    @click="openCreate">{{ tr('新建定时任务') }}</n-button>
        </template>
        <template #refresh><page-refresh :failed="failed" :loading="listLoading" :disabled="saving" @refresh="load(false, true)" /></template>
      </page-toolbar>
    </template>

    <n-text depth="3" class="page-hint">
      {{ tr('到点为目标项目独立执行（不依赖当前打开的页面）；错过时间点/窗口不补跑， 时间段结束会取消进行中的任务（当前批次收尾）。') }}
    </n-text>

    <n-data-table :loading="listLoading" :columns="columns" :data="tasks" size="small" :scroll-x="1060"
                  :row-key="(r: SchedTask) => r.id">
      <template #empty><n-empty v-if="!failed && !listLoading" :description="tr('还没有定时任务')" /></template>
    </n-data-table>

    <n-modal v-if="active" class="rt-modal-compact rt-form-modal" :mask-closable="false" v-model:show="formVisible" preset="card"
             :closable="!saving" :close-on-esc="!saving"
             :title="editingId ? tr('编辑定时任务') : tr('新建定时任务')"
            >
      <n-space vertical size="small">
        <!-- 执行内容 -->
        <n-divider title-placement="left" style="margin: 4px 0 2px">{{ tr('执行内容') }}</n-divider>
        <n-input v-model:value="form.name" :maxlength="100" :placeholder="tr('任务名称（如：半夜批量翻译）')" />
        <n-space align="center">
          <n-text class="fld-label">{{ tr('目标项目') }}</n-text>
          <n-select :value="form.projectId" @update:value="selectProject" :options="projectOptions" :disabled="!!editingId"
                    style="flex: 1" :placeholder="tr('到点后独立执行的项目')" />
        </n-space>
        <n-space align="center">
          <n-text class="fld-label">{{ tr('任务类型') }}</n-text>
          <n-select :value="form.kind" :options="kindOptions" style="flex: 1" :disabled="!!editingId"
                    @update:value="applyKindDefaults" />
        </n-space>
        <n-space v-if="paramKind === 'scope'" align="center" wrap>
          <n-text class="fld-label">{{ tr('范围') }}</n-text>
          <n-select :value="String(form.params.filter_mode || 'all')" style="width: 110px"
                    :options="[
                      { label: tr('全部'), value: 'all' },
                      { label: tr('仅未翻译'), value: 'untranslated' },
                      { label: tr('仅已翻译'), value: 'translated' },
                    ]"
                    @update:value="(v: string) => { form.params.filter_mode = v }" />
          <n-input v-if="form.kind === 'texts.translate-all.dialogue' || form.params.character"
                   v-model:value="(form.params.character as string)" size="small"
                   style="width: 130px" :placeholder="tr('角色变量名（可选）')" />
          <n-input v-model:value="(form.params.search as string)" size="small"
                   style="flex: 1; min-width: 140px" :placeholder="tr('搜索过滤（可选）')" />
        </n-space>
        <n-space v-else-if="paramKind === 'mode'" align="center">
          <n-text class="fld-label">{{ tr('模式') }}</n-text>
          <n-radio-group :value="String(form.params.mode)" size="small"
                         @update:value="(v: string) => applyKindDefaults('names.translate-all.' + v)">
            <n-radio-button value="both" :disabled="!!editingId && form.kind !== 'names.translate-all.both'">{{ tr('翻译+分析') }}</n-radio-button>
            <n-radio-button value="name" :disabled="!!editingId && form.kind !== 'names.translate-all.name'">{{ tr('仅翻译') }}</n-radio-button>
            <n-radio-button value="analyze" :disabled="!!editingId && form.kind !== 'names.translate-all.analyze'">{{ tr('仅分析') }}</n-radio-button>
          </n-radio-group>
        </n-space>
        <n-space v-else-if="paramKind === 'shell'" align="center">
          <n-text class="fld-label">{{ tr('导出') }}</n-text>
          <n-checkbox :checked="Boolean(form.params.shell)"
                      @update:checked="(v: boolean) => { form.params.shell = v }">
            {{ tr('打包为 macOS 应用；非 Mac 游戏无需设置') }}
          </n-checkbox>
        </n-space>
        <n-text v-else-if="form.kind === 'embedded.auto'" depth="3" class="rt-fs12">
          {{ uiLocale === 'zh-Hans' ? '只用本地规则扫描并保存候选，不调用模型、不等待确认。'
             : tr('扫描只运行本地规则。加入或跳过会自动保存，关闭后可继续。点击“应用提取”才会更新翻译表。') }}
        </n-text>
        <n-text v-else-if="form.kind === 'backup.verify'" depth="3" class="rt-fs12">
          {{ uiLocale === 'zh-Hans' ? '仅校验执行时目标项目已关联的当前原游戏备份。'
             : tr('目标项目') + ' · ' + tr('已关联') + ' · ' + tr('原游戏备份') }}
        </n-text>
        <n-space v-else-if="form.kind === 'embedded.scan'" align="center">
          <n-checkbox :checked="Boolean(form.params.skip_ai_prescreen)"
                      @update:checked="(v: boolean) => { form.params.skip_ai_prescreen = v }">
            {{ tr('跳过') }} AI {{ tr('预筛') }}
          </n-checkbox>
          <n-text depth="3" class="rt-fs12">{{ tr('等待确认') }}</n-text>
        </n-space>
        <n-checkbox v-else-if="form.kind === 'graph.story-build'" :checked="Boolean(form.params.incremental)"
                    @update:checked="(v: boolean) => { form.params.incremental = v }">
          {{ tr('增量更新') }}
        </n-checkbox>

        <!-- 执行计划 -->
        <n-divider title-placement="left" style="margin: 4px 0 2px">{{ tr('执行计划') }}</n-divider>
        <n-radio-group v-model:value="form.schedule_type" size="small">
          <n-radio-button value="delay">{{ tr('倒计时') }}</n-radio-button>
          <n-radio-button value="at">{{ tr('时间点') }}</n-radio-button>
          <n-radio-button value="window">{{ tr('时间段') }}</n-radio-button>
        </n-radio-group>

        <n-space v-if="form.schedule_type === 'delay'" align="center">
          <n-text class="fld-label">{{ tr('触发于') }}</n-text>
          <n-input-number v-model:value="form.delayMinutes" :min="1" style="width: 90px" />
          <n-select :value="form.delayUnit" style="width: 90px"
                    :options="[
                      { label: tr('分钟后'), value: 1 }, { label: tr('小时后'), value: 60 },
                      { label: tr('天后'), value: 1440 },
                    ]"
                    @update:value="(v: number) => { form.delayUnit = v }" />
          <n-text depth="3" class="rt-fs12">{{ tr('之后触发一次，自动停用') }}</n-text>
        </n-space>

        <n-space v-else-if="form.schedule_type === 'at'" align="center" wrap>
          <n-text class="fld-label">{{ tr('触发于') }}</n-text>
          <n-date-picker v-model:value="form.atTs" type="datetime" style="width: 220px"
                         :is-date-disabled="(ts: number) => ts < new Date().setHours(0, 0, 0, 0)" />
        </n-space>

        <n-space v-else align="center" wrap>
          <n-text class="fld-label">{{ tr('每天窗口') }}</n-text>
          <n-time-picker v-model:formatted-value="form.winStart" format="HH:mm"
                         :clearable="false" style="width: 100px" />
          <n-text depth="3">–</n-text>
          <n-time-picker v-model:formatted-value="form.winEnd" format="HH:mm"
                         :clearable="false" style="width: 100px" />
        </n-space>

        <n-space align="center">
          <n-text class="fld-label">{{ tr('循环') }}</n-text>
          <n-select :value="form.schedule_type === 'delay' ? 'once' : form.repeat_policy"
                    :disabled="form.schedule_type === 'delay'" style="width: 110px"
                    :options="REPEAT_OPTIONS"
                    @update:value="(v: 'once' | 'daily') => { form.repeat_policy = v }" />
          <n-text depth="3" class="rt-fs12">
            {{ form.schedule_type === 'delay' ? tr('倒计时恒为一次')
               : form.schedule_type === 'window' ? tr('窗口结束自动取消进行中的任务')
               : '' }}
          </n-text>
        </n-space>

        <n-text depth="3" class="rt-fs12">
          {{ tr('到点为目标项目独立执行；错过时间点/窗口不补跑。') }}
        </n-text>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="saving" @click="formVisible = false">{{ tr('取消') }}</n-button>
          <n-button type="primary" :loading="saving" @click="submitForm">
            {{ editingId ? tr('保存') : tr('创建') }}
          </n-button>
        </n-space>
      </template>
    </n-modal>
  </page-shell>
</template>

<style scoped>
/* 表单左标签列：全表单统一宽度，避免行与行错位 */
.fld-label {
  width: 64px;
  flex: none;
  font-size: 12px;
}
</style>
