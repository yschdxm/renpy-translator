<script setup lang="ts">
import { tr } from '../i18n'
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { NButton, NCheckbox, NPagination, NSelect, NTag, useDialog, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import { useJobTask } from '../composables/useJobTask'
import { useSessionStore } from '../stores/session'
import ListSearch from './ListSearch.vue'
import ReviewModal from './ReviewModal.vue'
import SelectionBar from './SelectionBar.vue'
import { pageSelection } from '../lib/pageSelection'
import './nameReview.css'
import ReviewAI from './ReviewAI.vue'
import CodeSnippet from './CodeSnippet.vue'

const props = defineProps<{ initialTab?: Tab }>()
const checked = ref(new Set<string>())
const emit = defineEmits<{ close: []; changed: [] }>()
const { runJob, isRunning } = useJobTask()
const session = useSessionStore()
const message = useMessage()
const dialog = useDialog()
const tabs = {
  keep: '建议提取', check: '需要判断', risk: '存在风险', drop: '建议跳过',
  selected: '待应用', done: '已处理',
}
type Tab = keyof typeof tabs
interface Row {
  id: number; file: string; line: number; text: string; raw: string; hint: string
  kind: string; status: string; ai_danger: number; ai_keep: number
  ai_reason: string; ai_evidence: string; apply_path: string
}
interface Page {
  chosen: string[]; rows: Row[]; counts: Partial<Record<Tab, number>>; tab: Tab; page: number
  selected: number; risk: number
}
const labels = {
  scan: '扫描源码', select: '加入待应用', skip: '跳过', reset: '撤销决定',
  apply: '应用提取', undo: '撤销处理',
}
type Action = keyof typeof labels
const methods: Record<string, string[]> = {
  table: ['翻译表匹配', '通过显示文本查找译文，保留原有脚本。'],
  wrap: ['源码翻译标记', '导出时在副本中包裹拼接片段，使其在拼接前翻译。'],
  fstring: ['动态文本模板', '导出时把插值文本改写为可翻译模板，保留动态参数。'],
}
const kinds = [{get label() { return tr('全部类型') },value:''},{get label() { return tr('屏幕文字') },value:'screen'},
  {get label() { return tr('脚本数据') },value:'python'},{get label() { return tr('动态模板') },value:'fstring'}]
const result = shallowRef<Page>()
const position = ref(0)
const search = ref('')
const kind = ref('')
const processed = ref('')
const loading = ref(false)
const error = ref(false)
const locked = computed(() => auto.value || loading.value || isRunning.value || error.value)
const row = computed(() => result.value?.rows[position.value])
const tab = computed(() => result.value?.tab)
const total = computed(() => result.value?.counts[result.value.tab] || 0)
const method = computed(() => methods[row.value?.apply_path || (row.value?.kind === 'fstring' ? 'fstring' : 'table')]!)
const list = ref<HTMLElement>()
let seq = 0
let timer: ReturnType<typeof setTimeout>
let closed = false
const pageKeys = computed(() => result.value?.rows.map(r => String(r.id)) ?? [])
const pageState = computed(() => pageSelection(pageKeys.value, key => checked.value.has(key)))
function togglePage(value: boolean) {
  if (locked.value) return
  for (const key of pageKeys.value) {
    if (value) checked.value.add(key)
    else checked.value.delete(key)
  }
}
function verdict(item: Row) {
  if (item.status === 'marked') return tr('人工 · 已提取')
  if (item.status === 'skipped') return tr('人工 · 已跳过')
  if (item.status === 'selected') return tr('人工 · 待应用')
  if (item.ai_keep === -1) return tr('未判定')
  return (item.ai_reason.startsWith('规则: ') ? tr('规则') : 'AI') + (item.ai_keep ? tr(' · 建议提取') : tr(' · 建议跳过'))
}
async function load(bucket: Tab | '' = '', page = 1, retain = false, pick: 'all' | '' = '') {
  if (closed) return
  const project = session.currentProject
  const focusId = row.value?.id
  const request = ++seq
  loading.value = true
  try {
    const data = await api.post<Page>('/api/current/embedded/review/page',
      {tab: bucket, processed:bucket==='done' ? processed.value : '', page, search: search.value, kind: kind.value, selection:!!pick})
    if (request !== seq || project !== session.currentProject) return
    if (data.tab !== result.value?.tab) checked.value.clear()
    if (pick === 'all' && data.tab === bucket) checked.value = new Set(data.chosen)
    result.value = data
    const same = retain ? data.rows.findIndex(r => r.id === focusId) : -1
    position.value = same >= 0 ? same : retain ? Math.max(0, Math.min(position.value, data.rows.length-1)) : 0
    if (!retain && list.value) list.value.scrollTop = 0
    error.value = false
  } catch (e) {
    if (request === seq) { error.value = true; toastError(message,e) }
  } finally { if (request === seq) loading.value = false }
}
async function reviewed() {
  checked.value.clear()
  clearTimeout(timer)
  await load(tab.value || '', result.value?.page || 1, true)
}
let poll: ReturnType<typeof setTimeout>
const auto = ref(false)
async function checkScan() {
  try {
    const res = await api.get<{scanning:boolean}>('/api/current/embedded/review/count')
    if (closed) return
    if (auto.value && !res.scanning) { checked.value.clear(); await load() }
    auto.value = res.scanning
    if (auto.value) poll = setTimeout(checkScan,2500)
  } catch { auto.value = false }
}
onMounted(() => { void load(props.initialTab); void checkScan() })
onUnmounted(() => { closed = true; clearTimeout(poll); ++seq; clearTimeout(timer) })
watch([search,kind,processed], () => {
  ++seq
  checked.value.clear()
  clearTimeout(timer)
  loading.value = true
  timer = setTimeout(() => load(tab.value === 'done' ? 'done' : ''),220)
})
function act(action: Action, bulk: boolean | 'checked' = false) {
  const data = result.value
  if (locked.value || !data) return
  const chosen = bulk === 'checked'
  const n = chosen ? checked.value.size : action === 'apply' ? data.selected : bulk ? total.value : 1
  const ids = chosen ? [...checked.value].map(Number) : !bulk && row.value && !['apply','scan'].includes(action) ? [row.value.id] : null
  if (chosen && !n) return
  const project = session.currentProject
  const payload = { action, ids, processed:data.tab==='done' ? processed.value : '', expected:n, tab:data.tab, page:data.page, search:search.value, kind:kind.value }
  async function submit() {
    if (closed || locked.value || project !== session.currentProject || data !== result.value) return
    loading.value = true
    try {
      const request = () => api.post<{job_id:string}>('/api/current/embedded/review/action',payload)
      if (['select','reset','skip'].includes(action)) {
        await request()
        if (ids) ids.forEach(id=>checked.value.delete(String(id)))
        else checked.value.clear()
        await load(data!.tab,data!.page,true)
      } else {
        await runJob(request, async status => {
          if (status === 'succeeded' && ['apply','undo'].includes(action)) {
            checked.value.clear()
            emit('changed')
          }
          if (action === 'scan') {
            processed.value = ''
            checked.value.clear()
            if (search.value || kind.value) search.value = kind.value = ''
            else await load()
          } else if (action === 'apply') await load()
          else await load(data!.tab,data!.page,true)
        })
      }
    } catch (e) { toastError(message,e) }
    finally { loading.value = false }
  }
  if (action === 'scan' || (!bulk && action !== 'apply' && action !== 'undo'
      && !(action === 'select' && row.value?.ai_danger))) return submit()
  const warning = action === 'apply' ? tr('将应用全部待应用项（含其他筛选范围），其中有 ') + data.risk + tr(' 条风险项。将更新翻译表和字符串列表。')
    : action === 'undo' ? tr('将撤销所选条目的提取或跳过决定。涉及提取时统一重建翻译表，保留已有字符串及译文。其他位置仍可能使用同一文本。')
    : (chosen ? tr('仅处理已勾选的条目，包含其他页面。') : bulk ? tr('作用于本分类当前筛选的所有页面。') : tr('仅处理当前条目。')) +
      (data.tab === 'risk' || (action === 'select' && data.tab === 'drop') ? tr('这些文本还用于逻辑、资源或键名，请先确认用途。') : '')
  dialog.warning({ maskClosable: false, title: tr(labels[action]) + ' · ' + n + tr(' 条'), content: warning,
    positiveText:tr('确认'), negativeText:tr('取消'), onPositiveClick: submit })
}
</script>

<template>
  <review-modal refreshable :refresh-disabled="loading || locked" @refresh="reviewed"
    kind="workspace" :show="true" :title="tr('内嵌文本审查')" @close="emit('close')">
    <template #actions>
      <span v-if="auto">{{ tr('正在本地扫描…') }}</span>
      <span v-else-if="isRunning">{{ tr('任务进行中，可在任务中心查看') }}</span>
      <n-button size="small" :disabled="locked" @click="act('scan')">{{ tr('重新扫描') }}</n-button>
      <ReviewAI v-if="result && tab !== 'done' && tab !== 'selected'" domain="embedded" :filters="{tab,search,kind}" :selected="[...checked]"
        :disabled="locked || !session.hasTranslator" :run-job="runJob" :finished="reviewed" />
      <n-button size="small" type="primary" :disabled="locked || !result?.selected" @click="act('apply')">
        {{ tr('应用提取') }} {{ result?.selected || 0 }} {{ tr('条') }}
      </n-button>
    </template>
    <div class="workspace">
      <div class="toolbar">
        <nav :aria-label="tr('内嵌文本审查')">
          <button v-for="(title,key) in tabs" :key="key" :aria-pressed="key === tab" :disabled="loading"
                @click="load(key)">{{ tr(title) }} <span>{{ result?.counts[key] || 0 }}</span></button>
        </nav>
      </div>
      <div class="toolbar row-controls">
        <list-search v-model:value="search" :placeholder="tr('搜索文字、文件或出处')" />
        <n-select v-model:value="kind" :options="kinds" size="small" class="review-scope" />
        <template v-if="row && tab !== 'done' && tab !== 'selected'">
          <n-button v-if="tab === 'keep' && !checked.size" size="small" :disabled="locked" @click="act('select',true)">{{ tr('全部加入') }} {{ total }} {{ tr('条') }}</n-button>
          <n-button v-if="tab === 'drop' && !checked.size" size="small" :disabled="locked" @click="act('skip',true)">{{ tr('全部跳过') }} {{ total }} {{ tr('条') }}</n-button>
        </template>
        <n-select v-if="tab==='done'" v-model:value="processed" size="small" style="width:140px"
          :options="[{label:tr('全部处理方式'),value:''},{label:tr('已提取'),value:'marked'},{label:tr('已跳过'),value:'skipped'}]" />
        <n-button v-if="row && tab === 'selected' && !checked.size" size="small" :disabled="locked" @click="act('reset',true)">{{ tr('移出筛选内') }} {{ total }} {{ tr('条') }}</n-button>
      </div>
      <div v-if="tab==='done'" class="hint">{{ tr('可按已提取、已跳过筛选，也可跨页勾选后一起撤销。撤销提取会保留已保存的译文。') }}</div>
      <div v-else class="hint">{{ tr('扫描只运行本地规则。加入或跳过会自动保存，关闭后可继续。点击“应用提取”才会更新翻译表。') }}</div>
      <div v-if="error" role="alert" class="empty">{{ tr('读取失败，请刷新重试。') }}</div>
      <div v-else-if="row && result" class="panes review-split">
        <aside>
          <div class="list-head">
            <selection-bar :page="pageState" :count="checked.size" :total="total" :disabled="locked"
              @toggle="togglePage" @clear="checked.clear()" @filtered="load(tab, result.page, true, 'all')" />
          </div>
          <div ref="list"  class="queue">
            <div class="entry" :class="{current:position===i, picked:checked.has(String(item.id))}" v-for="(item,i) in result.rows" :key="item.id">
              <n-checkbox :disabled="locked" :checked="checked.has(String(item.id))"
                :aria-label="tr('勾选 ') + item.text" @update:checked="v => v ? checked.add(String(item.id)) : checked.delete(String(item.id))" />
              <button class="summary" :aria-current="position === i" @click="position=i">
                <span class="mini">
                  <span :title="item.file">{{ item.file }} · {{ item.line }}</span>
                  <n-tag size="small" :type="item.ai_keep===1 && item.status==='pending' ? 'success' : item.ai_keep===-1 ? 'warning' : 'default'">{{ verdict(item) }}</n-tag>
                </span>
                <b>{{ item.text }}</b>
                <span><n-tag v-if="tab==='risk'" size="small" type="error">{{ tr('存在风险') }}</n-tag><template v-else>{{ item.hint || item.ai_reason }}</template></span>
              </button>
            </div>
          </div>
          <div class="list-foot review-pages">
            <n-pagination :page="result.page" size="small" :page-size="30" :item-count="total" :page-slot="5"
              :disabled="loading" @update:page="p => load(tab,p)" />
          </div>
        </aside>
        <main>
          <div :key="row.id" class="detail">
            <div class="meta">
              <n-tag size="small" :type="row.ai_keep === 1 ? 'success' : 'default'">{{ row.ai_keep === 1 ? tr('建议提取') : row.ai_keep === 0 ? tr('建议跳过') : tr('未判定') }}</n-tag>
              <span>{{ row.file }} {{ tr('· 第') }} {{ row.line }} {{ tr('行') }}</span>
              <ReviewAI v-if="!checked.size && tab !== 'done' && tab !== 'selected'" domain="embedded" :one="String(row.id)"
                :filters="{}" :selected="[]" :disabled="locked || !session.hasTranslator"
                :run-job="runJob" :finished="reviewed" />
            </div>
            <div class="example">
              <div><label>{{ tr('原文') }}</label><p dir="auto">{{ row.text }}</p></div>
            </div>
            <div v-if="row.ai_danger" class="risk">{{ tab === 'drop' ? tr('非显示用途') : tr('存在风险') }} {{ tr('· 同一文本可能参与条件判断、资源查找或用作键名，请核对源码后再加入。') }}</div>
            <p>{{ row.ai_reason || tr('规则无法确定该文本是否会显示给玩家。可查看源码或使用 AI 精审。') }}</p>
            <p v-if="row.ai_evidence">{{ tr('判定依据 ·') }} {{ row.ai_evidence }}</p>
            <h4>{{ tr('源码上下文') }}</h4>
            <code-snippet :file="row.file" :line="row.line" :literal="row.raw" />
            <h4>{{ tr(method[0]) }}</h4>
            <p>{{ tr(method[1]) }}</p>
          </div>
          <footer class="review-actions">
            <template v-if="checked.size">
              <n-button v-if="tab==='done'" type="primary" :disabled="locked" @click="act('undo','checked')">{{ tr('撤销所选') }} {{ checked.size }} {{ tr('条') }}</n-button>
              <n-button v-else-if="tab==='selected'" :disabled="locked" @click="act('reset','checked')">{{ tr('移出所选') }} {{ checked.size }} {{ tr('条') }}</n-button>
              <n-button v-else :disabled="locked" @click="act('skip','checked')">{{ tr('跳过所选') }} {{ checked.size }}</n-button>
              <n-button v-if="tab!=='done' && tab!=='selected'" type="primary" :disabled="locked" @click="act('select','checked')">{{ tr('加入待应用') }} {{ checked.size }}</n-button>
            </template>
            <template v-else>
            <template v-if="tab === 'done'">
              <n-button v-if="row.status === 'marked'" :disabled="locked" @click="act('undo')">{{ tr('撤销提取') }}</n-button>
              <n-button v-else :disabled="locked" @click="act('reset')">{{ tr('撤销跳过') }}</n-button>
            </template>
            <n-button v-else-if="tab === 'selected'" :disabled="locked" @click="act('reset')">{{ tr('移出待应用') }}</n-button>
            <template v-else>
              <n-button :disabled="locked" @click="act('skip')">{{ tr('跳过') }}</n-button>
              <n-button type="primary" :disabled="locked" @click="act('select')">{{ tr('加入待应用') }}</n-button>
            </template>
            </template>
          </footer>
        </main>
      </div>
      <div v-else class="empty">
        <strong>{{ loading ? tr('正在读取候选…') : search || kind ? tr('当前筛选没有匹配的文本') : tr('当前分类没有候选') }}</strong>
        <n-button v-if="search || kind || (tab==='done' && processed)" @click="search = kind = processed = ''">{{ tr('清除筛选') }}</n-button>
        <n-button v-else-if="result && !Object.keys(result.counts).length" type="primary" :disabled="locked" @click="act('scan')">{{ tr('扫描游戏源码') }}</n-button>
        <n-button v-else-if="result?.selected" @click="load('selected')">{{ tr('查看待应用') }} {{ result.selected }} {{ tr('条') }}</n-button>
      </div>
    </div>
  </review-modal>
</template>

<style scoped src="./reviewWorkspace.css"></style>
<style scoped>
.detail h4 { margin:18px 0 8px; }
.detail > p { color:var(--rt-text2); }
.risk { background:var(--rt-warningBg); color:var(--rt-warning); padding:10px; border-radius:6px; }
</style>
