<script setup lang="ts">
import DiscardDraftDialog from '../components/DiscardDraftDialog.vue'
import { useWorkspaceVisible } from '../composables/useWorkspaceVisible'
import { tr } from '../i18n'
import { computed, nextTick, onActivated, onDeactivated, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import EventTimeline from '../components/EventTimeline.vue'
import RequestInspector from '../components/RequestInspector.vue'
import { api } from '../api/client'
import { taskLabel } from '../lib/taskLabel'
import { NButton, NIcon, NModal, NSpin } from 'naive-ui'
import {
  CashOutline, LayersOutline, PieChartOutline, PulseOutline, PricetagsOutline,
} from '@vicons/ionicons5'
import { renderIcon } from '../components/icons'
import PageShell from '../components/PageShell.vue'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import Pager from '../components/Pager.vue'
import UsagePrices from '../components/UsagePrices.vue'
import QuotaSettings from '../components/QuotaSettings.vue'
import { useSessionStore } from '../stores/session'
import { projectId, sessionId } from '../workspace'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import UsageTrend from '../components/UsageTrend.vue'
import UsageRequests from '../components/UsageRequests.vue'
import { useUsageReport, size } from '../composables/useUsageReport'
import { costs, formatNumber, percent, units, type UsageGroup } from '../lib/usage'

const {
  report, filters, page, count, groups, projects, options, tab, sort, order, loading, error,
  valid, range, shownRange, switchBucket, pickTime, pickGroup, reset, sortBy, refresh, reloadAfterWrite, history,
} = useUsageReport()
const summary = computed(() => report.value?.summary)
const tabs = { requests: '请求日志', provider: '供应商', model: '模型', project: '项目' }
const dimensions = { project: '项目', provider: '供应商', model: '模型', task: '任务' }
const choices = computed(() => ({
  project: options.value.projects, provider: options.value.providers,
  model: options.value.models, task: options.value.tasks,
}))
function labelFor(key: string, value: string) {
  if (key === 'task') return value ? taskLabel(value) : ''
  if (key === 'project') {
    const label = projects.get(value) || value
    if (value === 'legacy' || value === 'none' || label === '非项目请求' || label === '历史未知项目') return tr(label)
    return label
  }
  return value
}
function groupLabel(row: UsageGroup) {
  if (tab.value === 'project' && ['none', 'legacy'].includes(row.key)) return tr(row.label)
  if (!row.key && row.label === '未知配置') return tr('未知配置')
  return row.label
}
const status = ref('')
const code = computed({
  get: () => status.value === 'http' || /^\d/.test(filters.status) ? 'http' : filters.status,
  set: (value: string) => {
    status.value = value
    filters.status = value === 'http' ? '' : value
  },
})
function clear() {
  status.value = ''
  reset()
}
const pricesOpen = ref(!!readDraft('usage.prices'))
const session = useSessionStore()
const localHome = computed(() => !projectId && !sessionId && !session.remote
  && ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname))
const quotaOpen = ref(localHome.value && !pricesOpen.value && !!readDraft('usage.quota'))
const quota = ref<InstanceType<typeof QuotaSettings>>()
const discardQuota = ref(false)
function closeQuota() {
  if (quota.value?.saving) return
  if (quota.value?.dirty) discardQuota.value = true
  else quotaOpen.value = false
}
const prices = ref<InstanceType<typeof UsagePrices>>()
const confirmDiscard = ref(false)
function closePrices() {
  if (prices.value?.saving) return
  if (prices.value?.dirty) confirmDiscard.value = true
  else pricesOpen.value = false
}
function discardForm(kind: 'prices' | 'quota') {
  writeDraft('usage.' + kind, null, false)
  if (kind === 'prices') pricesOpen.value = false
  else quotaOpen.value = false
}
const expanded = ref(new Set<string>())
function toggle(key: string) {
  if (expanded.value.has(key)) expanded.value.delete(key)
  else expanded.value.add(key)
}
interface GroupRow { row: UsageGroup, parent?: UsageGroup }
function drillGroup({ row, parent }: GroupRow) {
  if (row.key) pickGroup(parent || row, parent ? row.key : undefined)
}
const groupRows = computed(() => groups.value.flatMap(group => {
  const rows: GroupRow[] = [{ row: group }]
  if (expanded.value.has(group.key)) {
    for (const row of group.configs || []) rows.push({ row, parent: group })
  }
  return rows
}))
const requestMode = computed(() => tab.value === 'requests')
const route = useRoute()
const ledger = ref<HTMLElement>()
const selected = ref<number>()
const detailOpen = ref(false)
let detailScrollTop: number | null = null
const following = ref(false)
const clearing = ref(false)
const confirmClear = ref(false)
const clearFailed = ref(false)
const events = computed(() => (report.value?.timeline ?? report.value?.requests ?? []).flatMap(row =>
  row.id == null ? [] : [{ ...row, id: row.id, label: taskLabel(row.task) + ' · ' + row.model }]))
function saveDetailScroll() {
  if (detailOpen.value) return
  const el = ledger.value?.closest<HTMLElement>('.page-shell__body')
  detailScrollTop = el ? el.scrollTop : null
}
async function restoreDetailScroll() {
  const top = detailScrollTop
  detailScrollTop = null
  if (top === null) return
  await nextTick()
  const el = ledger.value?.closest<HTMLElement>('.page-shell__body')
  if (el) el.scrollTop = top
}
function closeDetail() {
  if (!detailOpen.value) return
  detailOpen.value = false
  void restoreDetailScroll()
}
function inspect(raw: unknown) {
  const id = Number(Array.isArray(raw) ? raw[0] : raw)
  if (!Number.isSafeInteger(id) || id <= 0) return
  saveDetailScroll()
  following.value = false
  tab.value = 'requests'
  selected.value = id
  detailOpen.value = true
}
watch(() => route.path === '/usage' && route.query.project, value => {
  if (typeof value === 'string' && /^[\w-]{1,128}$/.test(value)) filters.project = value
}, { immediate:true })
watch(() => route.path === '/usage' && route.query.logId, raw => {
  if (raw) inspect(raw)
}, { immediate: true })
watch([filters, tab], () => {
  selected.value = undefined
  detailOpen.value = false
  detailScrollTop = null
  confirmClear.value = false
}, { flush: 'sync' })

const active = ref(true)
onActivated(() => { active.value = true })
onDeactivated(() => {
  active.value = false
  detailOpen.value = false
  detailScrollTop = null
})
onUnmounted(() => { active.value = false })
const workspaceVisible = useWorkspaceVisible()
watch([following, active, requestMode, workspaceVisible], ([follow, visible, requests, shown], previous, cleanup) => {
  if (!follow || !visible || !requests || !shown) return
  if (previous[3] === false && !loading.value && !clearing.value) void refresh()
  const timer = setInterval(() => {
    if (!document.hidden && !loading.value && !clearing.value) void refresh()
  }, 2500)
  cleanup(() => clearInterval(timer))
})
async function clearDetails() {
  if (clearing.value) return
  clearing.value = true
  clearFailed.value = false
  try {
    await api.del('/api/logs/api')
    selected.value = undefined
    detailOpen.value = false
    detailScrollTop = null
    confirmClear.value = false
    if (report.value) report.value = { ...report.value, requests: [], timeline: [], total: 0 }
    page.value = 1
    await reloadAfterWrite()
  } catch {
    clearFailed.value = true
  } finally {
    clearing.value = false
  }
}
watch([() => history.value.length, page], () => {
  if (report.value && (history.value.length || page.value > 1)) {
    ledger.value?.scrollIntoView?.({ block: 'nearest' })
  }
}, { flush: 'post' })
</script>

<template>
  <page-shell class="usage">
    <template #head>
      <page-toolbar>
        <template #title><page-header :title="tr('用量统计')" help-section="19" /></template>
        <template #actions>
          <n-button size="small" type="primary" :render-icon="renderIcon(PricetagsOutline)"
                    @click="confirmDiscard = false; pricesOpen = true">{{ tr('配置价格') }}</n-button>
          <n-button v-if="localHome" size="small" @click="discardQuota = false; quotaOpen = true">
            {{ tr('配额与预算') }}
          </n-button>
        </template>
        <template #refresh><page-refresh :loading="loading" @refresh="refresh" /></template>
      </page-toolbar>
      <div class="page-filters filters">
        <select v-model.number="filters.days" :aria-label="tr('统计范围')" @change="range(filters.days)">
          <option :value="1">{{ tr('今天') }}</option><option :value="-1">{{ tr('昨天') }}</option>
          <option :value="7">{{ tr('近 7 天') }}</option><option :value="30">{{ tr('近 30 天') }}</option><option :value="365">{{ tr('近一年') }}</option>
          <option :value="1825">{{ tr('近五年') }}</option><option :value="0">{{ tr('自定义') }}</option>
        </select>
        <input v-model="filters.start" type="date" :aria-label="tr('开始日期')" @change="range(0)" />
        <span>{{ tr('至') }}</span>
        <input v-model="filters.end" type="date" :aria-label="tr('结束日期')" @change="range(0)" />
        <select v-for="(label, key) in dimensions" :key="key" v-model="filters[key]" :aria-label="tr(label)"
                :title="labelFor(key, filters[key])" @change="key === 'provider' && (filters.config = '')">
          <option value="">{{ tr('全部') }} {{ tr(label) }}</option>
          <option v-if="filters[key] && !choices[key].includes(filters[key])" :value="filters[key]">
            {{ labelFor(key, filters[key]) }}
          </option>
          <option v-for="item in choices[key]" :key="item" :value="item">{{ labelFor(key, item) }}</option>
        </select>
        <n-button v-if="filters.hour" size="small" secondary type="primary" @click="filters.hour = ''">
          {{ filters.hour }}:00 ×
        </n-button>
        <n-button v-if="filters.config" size="small" secondary type="primary" :title="filters.config" @click="filters.config = ''">
          <span class="rt-truncate" style="max-width: 160px">{{ filters.config }}</span> ×
        </n-button>
        <n-button v-if="history.length" size="small" @click="Object.assign(filters, history.pop())">{{ tr('撤销筛选') }}</n-button>
        <n-button size="small" quaternary @click="clear">{{ tr('重置') }}</n-button>
      </div>
    </template>

    <div class="content rt-fs13">
      <div v-if="error" role="alert" class="rt-error">
        {{ report ? tr('刷新失败，仍显示上次结果') : tr('查询失败') }} · {{ error }}
        <n-button size="small" @click="refresh">{{ tr('重试') }}</n-button>
      </div>
      <div v-if="!valid" role="alert" class="rt-error">{{ tr('请核对起止日期与 HTTP 状态码（100–599）。') }}</div>
      <div v-else-if="loading && !report" class="empty"><n-spin size="small" /> {{ tr('正在查询用量…') }}</div>
      <template v-if="summary && report">
        <div class="overview">
          <section>
            <div><n-icon :component="CashOutline" />{{ tr('已知预估费用') }}</div>
            <b v-for="amount in costs(summary)" :key="amount">{{ amount }}</b>
            <span>{{ tr('已计价') }} {{ formatNumber(summary.priced) }}/{{ formatNumber(summary.count) }}</span>
          </section>
          <section>
            <div><n-icon :component="PulseOutline" />{{ tr('请求次数') }}</div>
            <b>{{ formatNumber(summary.count) }}</b>
            <span>{{ tr('含失败') }} {{ formatNumber(summary.failed) }} {{ tr('次') }}
              <template v-if="summary.retries != null"> {{ tr('· 重试') }} {{ summary.retries }} {{ tr('· 逻辑请求') }} {{ summary.logical }}</template>
            </span>
          </section>
          <section>
            <div><n-icon :component="LayersOutline" />{{ tr('Token 消耗') }}</div>
            <b>{{ formatNumber(summary.tokens) }}</b>
            <span>{{ tr('完整') }} {{ formatNumber(summary.measured) }}/{{ formatNumber(summary.count) }}</span>
          </section>
          <section>
            <div><n-icon :component="PieChartOutline" />{{ tr('缓存命中率') }}</div>
            <b>{{ percent(summary.cache_rate) }}</b>
            <span>{{ tr('可计量') }} {{ formatNumber(summary.cache_measured) }}/{{ formatNumber(summary.count) }}</span>
          </section>
        </div>
        <div v-if="summary.count" class="notes rt-t2 rt-fs12">
          <span v-if="summary.priced !== summary.count">{{ tr('未完整计价，仅汇总已知费用。') }}</span>
          <span v-for="(n, field) in report.missing_prices" :key="field" class="rt-error">
            {{ tr('配置价格') }} · {{ tr(units[field]) }} {{ tr('未配置') }} ({{ n }} {{ tr('次') }})
          </span>
          <span v-if="summary.measured !== summary.count">{{ tr('部分用量缺失。') }}</span>
          <span v-if="report.missing_hours">{{ report.missing_hours }} {{ tr('次历史请求仅有日汇总，未绘入小时趋势。') }}</span>
        </div>
      </template>
      <usage-trend v-show="!!summary?.count" :bucket="shownRange.bucket" :start="shownRange.start" @update:bucket="switchBucket"
                   :end="shownRange.end" :series="report?.series || []" @pick="pickTime" />
      <section v-if="requestMode" class="inspect-tools">
        <div class="tools">
          <span class="rt-t2 rt-fs12">{{ tr('AI 调用始终记录在本地，详情包含游戏文本，请谨慎分享。') }}</span>
          <label><input v-model="following" type="checkbox" /> {{ tr('跟随最新') }}</label>
          <n-button size="small" :disabled="!events.length || clearing" @click="confirmClear = true; clearFailed = false">
            {{ tr('清空详情') }}
          </n-button>
        </div>
        <div v-if="report?.warning" role="alert" class="rt-error">{{ tr('调用记录保存失败 · ') + report.warning }}</div>
        <div v-if="confirmClear" class="tools" role="alert">
          <strong>{{ tr('清空本地 AI 调用详情？') }}</strong>
          {{ tr('请求与响应详情无法恢复。每日用量会保留，新请求仍会记录。') }}
          <span v-if="clearFailed" class="rt-error">{{ tr('清空失败') }}</span>
          <n-button size="small" :disabled="clearing" @click="confirmClear = false">{{ tr('取消') }}</n-button>
          <n-button size="small" type="error" :loading="clearing" @click="clearDetails">{{ tr('确认清空') }}</n-button>
        </div>
        <event-timeline v-if="events.length" :events="events" :selected="selected" @select="inspect" />
      </section>
      <div ref="ledger" class="ledger">
        <div class="tools">
          <div class="tabs">
            <button v-for="(label, key) in tabs" :key="key" type="button" :aria-pressed="tab === key"
                    @click="tab = key">{{ tr(label) }}</button>
          </div>
          <select v-model="code" :aria-label="tr('状态')">
            <option value="">{{ tr('全部状态') }}</option><option value="success">{{ tr('成功') }}</option>
            <option value="error">{{ tr('失败') }}</option><option value="http">{{ tr('状态码') }}</option>
          </select>
          <input v-if="code === 'http'" v-model="filters.status" :aria-label="tr('HTTP 状态码')" :placeholder="tr('如 429')"
                 inputmode="numeric" maxlength="3" />
        </div>
        <keep-alive>
          <usage-requests v-if="requestMode" :rows="report?.requests || []"
                          :active="selected" :sort="sort" :order="order" @sort="sortBy" @select="inspect" />
        </keep-alive>
        <div v-if="!requestMode && groups.length" class="usage-scroll">
          <table :aria-label="tr(tabs[tab]) + tr('汇总')">
            <thead><tr>
              <th>{{ tr(tabs[tab]) }}</th><th>{{ tr('请求次数') }}</th><th>{{ tr('失败') }}</th><th>{{ tr('费用') }}</th><th>{{ tr('已计价') }}</th>
              <th>Token ↓</th><th>{{ tr('输入') }}</th><th>{{ tr('输出') }}</th><th>{{ tr('缓存命中率') }}</th>
            </tr></thead>
            <tbody>
              <tr v-for="{ row, parent } in groupRows" :key="JSON.stringify([parent?.key, row.key])"
                  :class="{ child: parent, drillable: row.key }" @click="drillGroup({ row, parent })">
                <td :title="groupLabel(row)">
                  <button v-if="row.configs?.length" type="button" :aria-expanded="expanded.has(row.key)"
                          :aria-label="tr('配置 · ') + row.label" @click.stop="toggle(row.key)">
                    {{ expanded.has(row.key) ? '▾' : '▸' }}
                  </button>
                  <button v-if="row.key" class="rt-primary" type="button"
                          @click.stop="drillGroup({ row, parent })">{{ groupLabel(row) }}</button>
                  <template v-else>{{ groupLabel(row) }}</template>
                </td>
                <td>{{ formatNumber(row.count) }}</td><td>{{ formatNumber(row.failed) }}</td>
                <td><div v-for="amount in costs(row)" :key="amount">{{ amount }}</div></td>
                <td>{{ formatNumber(row.priced) }}/{{ formatNumber(row.count) }}</td>
                <td class="tokens">
                  <span v-if="row.tokens != null && summary?.tokens" :style="{ width: (100 * row.tokens / summary.tokens) + '%' }" />
                  <strong>{{ formatNumber(row.tokens) }}</strong>
                </td>
                <td>{{ formatNumber(row.input) }}</td><td>{{ formatNumber(row.output) }}</td>
                <td>{{ percent(row.cache_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="summary?.count === 0 && !report?.total" class="empty">{{ tr('当前范围没有请求，请调整筛选或重置。') }}</div>
        <div v-else-if="report && requestMode && !report.total" class="empty">{{ tr('请求明细已清理，仍可查看汇总与趋势。') }}</div>
      </div>
    </div>

    <template #foot>
      <div v-if="summary && report" class="footer rt-t2 rt-fs12">
        <span v-if="requestMode">{{ tr('可查看') }} {{ report.total }} {{ tr('条明细，范围内共记录') }} {{ formatNumber(summary.count) }} {{ tr('次请求') }}</span>
        <span v-else>{{ tr('按 Token 消耗降序排列，选择名称查看请求') }}</span>
        <pager v-model:page="page" :page-size="size" :item-count="count || 0" :show-size-picker="false" />
      </div>
    </template>
    <n-modal :show="detailOpen && selected != null" class="rt-detail-modal request-detail-modal"
             :mask-closable="false" :close-on-esc="true" preset="card"
             :title="selected != null ? tr('请求详情') + ' #' + selected : tr('请求详情')"
             style="width: min(1120px, 94vw); height: min(86vh, 920px); max-height: 90vh; display: flex; flex-direction: column"
             :content-style="{ display: 'flex', flexDirection: 'column', minHeight: 0, overflow: 'hidden', padding: 'var(--rt-space-3) var(--rt-space-4)' }"
             @update:show="v => { if (!v) closeDetail() }">
      <request-inspector v-if="detailOpen && selected != null" :id="selected" embedded @close="closeDetail" />
    </n-modal>
    <n-modal class="rt-modal-standard rt-form-modal" v-if="localHome" :show="active && quotaOpen" :closable="!quota?.saving" :close-on-esc="!quota?.saving" :mask-closable="false" preset="card" :title="tr('配额与预算')"
             @update:show="v => { if (!v) closeQuota() }">
      <quota-settings v-if="quotaOpen" ref="quota" :models="options.models" />
    </n-modal>
    <discard-draft-dialog :show="localHome && active && quotaOpen && discardQuota" :action="tr('放弃并关闭')"
                          @cancel="discardQuota = false" @discard="discardForm('quota')" />
    <n-modal class="rt-modal-standard rt-form-modal" :show="active && pricesOpen" :closable="!prices?.saving" :close-on-esc="!prices?.saving" :mask-closable="false" preset="card" :title="tr('用量计价')"
             @update:show="closePrices">
      <div class="modal-scroll"><usage-prices ref="prices" @repriced="reloadAfterWrite" /></div>
    </n-modal>
    <discard-draft-dialog :show="active && pricesOpen && confirmDiscard" :title="tr('放弃未保存的价格修改？')"
                          :action="tr('放弃并关闭')" @cancel="confirmDiscard = false" @discard="discardForm('prices')" />
  </page-shell>
</template>

<style scoped>
.usage { container: usage / inline-size; font-variant-numeric: tabular-nums; }
.filters, .tools, .footer { display: flex; align-items: center; flex-wrap: wrap; gap: var(--rt-space-2); }
.inspect-tools { display: grid; gap: var(--rt-space-2); min-width: 0; grid-template-columns: minmax(0, 1fr); }
.inspect-tools .tools > span:first-child { margin-inline-end: auto; }
.inspect-tools label { display: inline-flex; gap: 4px; align-items: center; }
.usage :deep(select), .usage input:not([type=checkbox]) {
  height: 28px;
  padding: 0 var(--rt-space-2);
  font: inherit;
  font-size: var(--rt-fs-sm);
  color: var(--rt-text1);
  background: var(--rt-inputBg);
  border: 1px solid var(--rt-inputBorder);
  border-radius: var(--rt-radius-sm);
}
.usage :deep(select) { cursor: pointer; min-width: 96px; max-width: 180px; }
.filters select:not(:first-child) { flex: 1 1 112px; }
.usage :deep(select:hover) { border-color: var(--rt-primary); }
.ledger .tools input { width: 72px; }
.content { display: grid; gap: var(--rt-space-3); grid-template-columns: minmax(0, 1fr); }
.overview { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--rt-space-3); }
.overview section, .trend, .ledger {
  background: var(--rt-surface1);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  box-shadow: var(--rt-shadowSm);
}
.overview section { padding: var(--rt-space-3) var(--rt-space-4); overflow-wrap: anywhere; }
.overview div { color: var(--rt-text2); display: flex; align-items: center; gap: var(--rt-space-2); }
.overview .n-icon { color: var(--rt-primary); font-size: var(--rt-fs-lg); }
.overview section:first-child .n-icon { color: var(--rt-success); }
.overview section:last-child .n-icon { color: var(--rt-info); }
.overview b { display: block; font-size: var(--rt-fs-2xl); line-height: 1.35; margin: var(--rt-space-1) 0; }
.overview span { font-size: var(--rt-fs-xs); color: var(--rt-text2); }
.notes:empty { display: none; }
.ledger {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--rt-space-2);
  padding: var(--rt-space-3) var(--rt-space-4);
}
.ledger :deep(.columns[open]), .ledger :deep(.usage-scroll), .empty { grid-column: 1 / -1; }
.tabs { display: flex; flex-wrap: wrap; margin-inline-end: auto; gap: var(--rt-space-1); }
.ledger :deep(button) {
  color: inherit;
  cursor: pointer;
  font: inherit;
  border: none;
  background: transparent;
  padding: 0;
}
.ledger :deep(.rt-primary), .ledger :deep(button:hover) { color: var(--rt-primary); }
.ledger :deep(.rt-primary:hover) { text-decoration: underline; }
.tabs button {
  color: var(--rt-text2);
  padding: var(--rt-space-1) var(--rt-space-3);
  border-radius: var(--rt-radius-sm);
}
.tabs button[aria-pressed=true] { color: var(--rt-primary); background: var(--rt-primaryBg); font-weight: 600; }
.ledger :deep(.usage-scroll) { overflow-x: auto; overflow-anchor: none; }
.ledger :deep(table) { border-collapse: collapse; width: 100%; text-align: end; white-space: nowrap; }
.ledger :deep(th), .ledger :deep(td) {
  padding: var(--rt-space-2);
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  border-bottom: 1px solid var(--rt-border);
}
.ledger :deep(th) { color: var(--rt-text2); font-weight: 500; background: var(--rt-surface0); }
.ledger :deep(tr:last-child td) { border: none; }
.ledger :deep(tbody tr:hover) { background: var(--rt-surface3); }
td:first-child, th:first-child { text-align: start; }
.child td:first-child { padding-inline-start: var(--rt-space-6); }
.drillable { cursor: pointer; }
td button[aria-expanded] { width: 24px; }
.tokens { position: relative; min-width: 96px; }
.tokens span { position: absolute; inset-block: 18%; inset-inline-end: 0; background: var(--rt-primaryBg); border-radius: var(--rt-radius-sm); }
.tokens strong { position: relative; }
.empty { color: var(--rt-text2); text-align: center; padding: var(--rt-space-6); }
.footer { justify-content: space-between; }
@container usage (max-width: 880px) {
  .overview { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--rt-space-2); }
  .overview section { padding: var(--rt-space-2) var(--rt-space-3); }
  .overview b { font-size: var(--rt-fs-xl); }
}
</style>
