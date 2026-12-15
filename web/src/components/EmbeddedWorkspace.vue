<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { NButton, NCheckbox, NInput, NModal, NPagination, NSelect, NTag, useDialog, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import { useJobTask } from '../composables/useJobTask'
import { useSessionStore } from '../stores/session'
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
const kinds = [{label:'全部类型',value:''},{label:'屏幕文字',value:'screen'},
  {label:'脚本数据',value:'python'},{label:'动态模板',value:'fstring'}]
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
const resultKeys = shallowRef<string[]>()
let resetting = false
const allChecked = computed(() => checked.value.size > 0 && checked.value.size === total.value)
function verdict(item: Row) {
  if (item.status === 'marked') return '人工 · 已提取'
  if (item.status === 'skipped') return '人工 · 已跳过'
  if (item.status === 'selected') return '人工 · 待应用'
  if (item.ai_keep === -1) return '未判定'
  return (item.ai_reason.startsWith('规则: ') ? '规则' : 'AI') + (item.ai_keep ? ' · 建议提取' : ' · 建议跳过')
}
function leaveResults() {
  resultKeys.value = undefined
  checked.value.clear()
  return load()
}
async function load(bucket: Tab | '' = '', page = 1, retain = false, pick: 'all' | 'auto' | '' = '') {
  if (closed) return
  const request = ++seq
  loading.value = true
  try {
    const data = await api.post<Page>('/api/current/embedded/review/page',
      {tab: bucket, processed:bucket==='done' ? processed.value : '', page, search: search.value, kind: kind.value, result_keys:resultKeys.value, selection:!!pick})
    if (request !== seq) return
    if (data.tab !== result.value?.tab) checked.value.clear()
    if (pick === 'all' || (pick === 'auto' && data.tab === 'keep')) checked.value = new Set(data.chosen)
    result.value = data
    position.value = retain ? Math.max(0, Math.min(position.value, data.rows.length-1)) : 0
    if (!retain && list.value) list.value.scrollTop = 0
    error.value = false
  } catch (e) {
    if (request === seq) { error.value = true; toastError(message,e) }
  } finally { if (request === seq) loading.value = false }
}
async function reviewed(keys?: string[]) {
  checked.value.clear()
  if (!keys?.length) return load(tab.value, result.value?.page,true)
  resetting = true
  search.value = kind.value = ''
  resultKeys.value = keys
  await nextTick()
  resetting = false
  clearTimeout(timer)
  await load('', 1, false, 'auto')
}
let poll: ReturnType<typeof setTimeout>
const auto = ref(false)
async function checkScan() {
  try {
    const res = await api.get<{scanning:boolean}>('/api/current/embedded/review/count')
    if (closed) return
    if (auto.value && !res.scanning) await load()
    auto.value = res.scanning
    if (auto.value) poll = setTimeout(checkScan,2500)
  } catch { auto.value = false }
}
onMounted(() => { void load(props.initialTab); void checkScan() })
onUnmounted(() => { closed = true; clearTimeout(poll); ++seq; clearTimeout(timer) })
watch([search,kind,processed], () => {
  if (resetting) return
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
  const payload = { action, ids, processed:data.tab==='done' ? processed.value : '', result_keys:resultKeys.value, expected:n, tab:data.tab, page:data.page, search:search.value, kind:kind.value }
  async function submit() {
    if (locked.value) return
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
            resultKeys.value = undefined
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
  const warning = action === 'apply' ? '将应用全部待应用项（含其他筛选范围），其中有 ' + data.risk + ' 条风险项。将更新翻译表和字符串列表。'
    : action === 'undo' ? '将撤销所选条目的提取或跳过决定。涉及提取时统一重建翻译表，保留已有字符串及译文。其他位置仍可能使用同一文本。'
    : (chosen ? '仅处理已勾选的条目，包含其他页面。' : bulk ? '作用于本分类当前筛选的所有页面。' : '仅处理当前条目。') +
      (data.tab === 'risk' || (action === 'select' && data.tab === 'drop') ? '这些文本还用于逻辑、资源或键名，请先确认用途。' : '')
  dialog.warning({ title: labels[action] + ' · ' + n + ' 条', content: warning,
    positiveText:'确认', negativeText:'取消', onPositiveClick: submit })
}
</script>

<template>
  <n-modal :show="true" preset="card" title="内嵌文本审查" :mask-closable="false"
    style="width:min(1140px,96vw)" :content-style="{padding: '0'}" @update:show="v => { if (!v) emit('close') }">
    <template #header-extra>
      <div class="bar">
        <span v-if="auto">正在本地扫描…</span>
        <span v-else-if="isRunning">任务进行中，可在任务中心查看</span>
        <n-button size="small" :disabled="loading" @click="load(tab, result?.page, true)">刷新</n-button>
        <n-button size="small" :disabled="locked" @click="act('scan')">重新扫描</n-button>
        <n-button size="small" type="primary" :disabled="locked || !result?.selected" @click="act('apply')">
          应用提取 {{ result?.selected || 0 }} 条
        </n-button>
      </div>
    </template>
    <div class="workspace">
      <nav>
        <button v-for="(title,key) in tabs" :key="key" :aria-pressed="key === tab" :disabled="loading"
                @click="load(key)">{{ title }} <span>{{ result?.counts[key] || 0 }}</span></button>
      </nav>
      <div class="bar toolbar">
        <n-input v-model:value="search" clearable size="small" style="width:240px" placeholder="搜索文字、文件或出处" />
        <n-select v-model:value="kind" :options="kinds" size="small" style="width:128px" />
        <template v-if="row && tab !== 'done' && tab !== 'selected'">
          <n-button v-if="tab === 'keep' && !checked.size" size="small" :disabled="locked" @click="act('select',true)">全部加入 {{ total }} 条</n-button>
          <n-button v-if="tab === 'drop' && !checked.size" size="small" :disabled="locked" @click="act('skip',true)">全部跳过 {{ total }} 条</n-button>
          <span v-if="checked.size">已选 {{ checked.size }}</span>
        </template>
        <n-select v-if="tab==='done'" v-model:value="processed" size="small" style="width:140px"
          :options="[{label:'全部处理方式',value:''},{label:'已提取',value:'marked'},{label:'已跳过',value:'skipped'}]" />
        <ReviewAI v-if="result && tab !== 'done' && tab !== 'selected'"  domain="embedded" :filters="{tab,search,kind,result_keys:resultKeys}" :selected="[...checked]"
          :disabled="locked || !session.hasTranslator" :run-job="runJob" :finished="reviewed" />
        <n-button v-if="row && tab === 'selected' && !checked.size" size="small" :disabled="locked" @click="act('reset',true)">移出筛选内 {{ total }} 条</n-button>
      </div>
      <div v-if="resultKeys" class="hint bar">
        <strong>本次 AI 审查 · {{ resultKeys.length }} 条</strong>
        <span>上方分类仅统计本次结果。<template v-if="tab==='keep' && checked.size">已选 {{ checked.size }} 条，请核对后加入待应用。</template></span>
        <n-button text type="primary" :disabled="loading" @click="leaveResults">查看全部文本</n-button>
      </div>
      <div v-else-if="tab==='done'" class="hint">可按已提取、已跳过筛选，也可跨页勾选后一起撤销。撤销提取会保留已保存的译文。</div>
      <div v-else class="hint">扫描只运行本地规则。加入或跳过会自动保存，关闭后可继续。点击“应用提取”才会更新翻译表。</div>
      <div v-if="error" class="empty">读取失败，请刷新重试。</div>
      <div v-else-if="row && result" class="panes">
        <aside>
          <div class="bar list-head">
            <n-checkbox :checked="allChecked" :indeterminate="checked.size > 0 && !allChecked" :disabled="locked"
              @update:checked="v => v ? load(tab,result?.page,true,'all') : checked.clear()">全选筛选结果（{{ total }} 条）</n-checkbox>
          </div>
          <div ref="list"  class="queue">
            <div class="entry" :class="{current:position===i, picked:checked.has(String(item.id))}" v-for="(item,i) in result.rows" :key="item.id">
              <n-checkbox :disabled="locked" :checked="checked.has(String(item.id))"
                :aria-label="'勾选 ' + item.text" @update:checked="v => v ? checked.add(String(item.id)) : checked.delete(String(item.id))" />
            <button :aria-current="position === i" @click="position=i">
              <span>{{ item.file }} · {{ item.line }}</span>
              <b>{{ item.text }}</b>
              <span class="verdict"><n-tag size="small" :type="item.ai_keep===1 && item.status==='pending' ? 'success' : item.ai_keep===-1 ? 'warning' : 'default'">{{ verdict(item) }}</n-tag>
                <n-tag v-if="tab==='risk'" size="small" type="error">存在风险</n-tag>
                <span v-else>{{ item.hint }}</span></span>
            </button>
            </div>
          </div>
          <div class="pager">
            <n-pagination :page="result.page" size="small" :page-size="30" :item-count="total" :page-slot="5"
              :disabled="loading" @update:page="p => load(tab,p)" />
          </div>
        </aside>
        <main>
          <div :key="row.id" class="detail">
            <div class="bar">
              <n-tag size="small" :type="row.ai_keep === 1 ? 'success' : 'default'">{{ row.ai_keep === 1 ? '建议提取' : row.ai_keep === 0 ? '建议跳过' : '未判定' }}</n-tag>
              <span>{{ row.file }} · 第 {{ row.line }} 行</span>
            </div>
            <h3>{{ row.text }}</h3>
            <div v-if="row.ai_danger" class="risk">{{ tab === 'drop' ? '非显示用途' : '存在风险' }} · 同一文本可能参与条件判断、资源查找或用作键名，请核对源码后再加入。</div>
            <p>{{ row.ai_reason || '规则无法确定该文本是否会显示给玩家。可查看源码或使用 AI 精审。' }}</p>
            <p v-if="row.ai_evidence">判定依据 · {{ row.ai_evidence }}</p>
            <h4>源码上下文</h4>
            <code-snippet :file="row.file" :line="row.line" :literal="row.raw" />
            <h4>{{ method[0] }}</h4>
            <p>{{ method[1] }}</p>
          </div>
          <footer class="bar">
            <template v-if="checked.size">
              <n-button text @click="checked.clear()">清空选择</n-button>
              <n-button v-if="tab==='done'" type="primary" :disabled="locked" @click="act('undo','checked')">撤销所选 {{ checked.size }} 条</n-button>
              <n-button v-else-if="tab==='selected'" :disabled="locked" @click="act('reset','checked')">移出所选 {{ checked.size }} 条</n-button>
              <n-button v-else :disabled="locked" @click="act('skip','checked')">跳过所选 {{ checked.size }}</n-button>
              <n-button v-if="tab!=='done' && tab!=='selected'" type="primary" :disabled="locked" @click="act('select','checked')">加入待应用 {{ checked.size }}</n-button>
            </template>
            <template v-else>
            <ReviewAI v-if="tab !== 'done' && tab !== 'selected'" domain="embedded" :one="String(row.id)"
              :filters="{}" :selected="[]" :disabled="locked || !session.hasTranslator"
              :run-job="runJob" :finished="reviewed" />
            <template v-if="tab === 'done'">
              <n-button v-if="row.status === 'marked'" :disabled="locked" @click="act('undo')">撤销提取</n-button>
              <n-button v-else :disabled="locked" @click="act('reset')">撤销跳过</n-button>
            </template>
            <n-button v-else-if="tab === 'selected'" :disabled="locked" @click="act('reset')">移出待应用</n-button>
            <template v-else>
              <n-button :disabled="locked" @click="act('skip')">跳过</n-button>
              <n-button type="primary" :disabled="locked" @click="act('select')">加入待应用</n-button>
            </template>
            </template>
          </footer>
        </main>
      </div>
      <div v-else class="empty">
        <strong>{{ loading ? '正在读取候选…' : search || kind ? '当前筛选没有匹配的文本' : '当前分类没有候选' }}</strong>
        <n-button v-if="search || kind || (tab==='done' && processed)" @click="search = kind = processed = ''">清除筛选</n-button>
        <n-button v-else-if="result && !Object.keys(result.counts).length" type="primary" :disabled="locked" @click="act('scan')">扫描游戏源码</n-button>
        <n-button v-else-if="result?.selected" @click="load('selected')">查看待应用 {{ result.selected }} 条</n-button>
      </div>
    </div>
  </n-modal>
</template>

<style scoped>
.workspace { height:min(760px,calc(100dvh - 104px)); display:flex; flex-direction:column; color:var(--rt-text1); }
.bar, nav, .pager { display:flex; align-items:center; gap:10px; }
.toolbar,nav { padding:0 22px; border-bottom:1px solid var(--rt-border); }
.toolbar { padding-block:10px; flex-wrap:wrap; }
nav button,.queue button { background:transparent; color:inherit; font:inherit; border:none; cursor:pointer; }
nav button { padding:10px; border-bottom:3px solid transparent; }
nav button[aria-pressed=true] { color:var(--rt-primary); font-weight:600; border-color:currentColor; }
nav span { padding:2px 6px; font-size:12px; border-radius:10px; background:var(--rt-surface3); }
.hint { padding:9px 24px; color:var(--rt-text2); font-size:13px; }
.panes { flex:1; display:grid; min-height:0; grid-template-columns:36% 1fr; border-top:1px solid var(--rt-border); }
aside, main { display:flex; flex-direction:column; min-height:0; min-width:0; }
aside { background:var(--rt-surface1); border-right:1px solid var(--rt-border); }
.queue,.detail { overflow:auto; flex:1; min-height:0; }
.entry { display:flex; align-items:center; padding-left:12px; }
.queue button { min-width:0; display:block; width:100%; padding:12px 16px; text-align:left; border-bottom:1px solid var(--rt-border); }
.list-head { min-height:46px; justify-content:space-between; padding:0 14px; border-bottom:1px solid var(--rt-border); }
.queue .verdict { display:flex; gap:8px; align-items:center; }
.entry.picked { background:color-mix(in srgb,var(--rt-primary) 8%,transparent); }
.entry:hover { background:var(--rt-surface3); }
.entry.current, .entry.current:hover { background:var(--rt-surfaceActive); box-shadow:inset 3px 0 var(--rt-primary); }
.queue span,.queue b { display:block; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }
.queue span,.detail .bar { font-size:12px; color:var(--rt-text3); }
.queue b { margin-block:4px; }
.pager,footer { justify-content:center; padding:14px; border-top:1px solid var(--rt-border); }
footer { justify-content:flex-end; }
.detail { padding:22px 26px; overflow-wrap:anywhere; }
.detail h3 { white-space:pre-wrap; }
.detail h4 { margin:18px 0 8px; }
.detail p { color:var(--rt-text2); }
.risk { background:var(--rt-warningBg); color:var(--rt-warning); padding:10px; border-radius:6px; }
.empty { flex:1; display:grid; justify-items:center; align-content:center; gap:16px; }
</style>
