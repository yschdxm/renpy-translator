<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
import { computed, onActivated, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NCard, NCheckbox, NEmpty, NInput, NInputGroup, NModal, NSelect, NSpace, NTag, NText, useDialog, useMessage } from 'naive-ui'
import PageShell from '../components/PageShell.vue'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import FileDropSelect from '../components/FileDropSelect.vue'
import { api, toastError } from '../api/client'
import { isGui, openFolder, pickDirectory } from '../api/native'
import { useJobTask } from '../composables/useJobTask'
import { bytes, status, type Inventory, type Original } from '../composables/preferences'
import { useProjectsStore } from '../stores/projects'
import { usePageActivation } from '../composables/pageActivation'
import { projectRepairRoute } from '../composables/projectRepairPrompt'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const projects = useProjectsStore()
const {runJob} = useJobTask()
const data = ref<Inventory>()
const filter = ref('全部')
const sort = ref('时间')
const search = ref('')
const selected = ref<string[]>([])
const attachVisible = ref(false)
const project = ref<string | null>(null)
const source = ref('')
const label = ref('')
const zip = ref<File | null>(null)
const uploading = ref(false)
usePageActivation(() => { attachVisible.value = false })
const rows = computed(() => (data.value?.items ?? []).filter(r =>
  (filter.value === '全部' || status(r) === filter.value)
  && [r.name,r.version,...r.current,...r.history].join(' ').toLowerCase().includes(search.value.trim().toLowerCase())
).sort((a,b) => sort.value === '大小' ? b.size - a.size : sort.value === '游戏'
  ? a.name.localeCompare(b.name) : b.created.localeCompare(a.created)))
const chosen = computed(() => rows.value.filter(r => selected.value.includes(r.id)))
const sum = (items: Original[] = []) => bytes(items.reduce((n,r) => n + (r.missing ? 0 : r.size), 0))
const options = (labels: string[]) => labels.map(value => ({ label: tr(value), value }))
const repairLinks = new Map<string, ReturnType<typeof projectRepairRoute>>()
async function refresh() {
  try {
    data.value = await api.get<Inventory>('/api/backups')
    const inventory = data.value
    repairLinks.clear()
    selected.value = []
    await projects.refresh()
    if (data.value !== inventory) return
    // 固定这次展示的关联，稍后全局项目列表刷新不能把按钮指向同名新项目。
    for (const p of projects.list)
      repairLinks.set(p.name, projectRepairRoute(p.name, p.project_id, p.generation))
  } catch (e) { toastError(message,e) }
}
onActivated(refresh)
function remove(items: Original[]) {
  const linked = items.some(r => r.current.length || r.history.length) || !!data.value?.unreadable.length
  dialog.warning({
    maskClosable: false,
    get title() { return tr('永久删除原游戏备份？') },
    content: tr('将删除 ') + items.length + tr(' 份备份，预计释放 ') + sum(items) + '。' +
      (linked ? tr('存在关联项目或无法确认的关联，删除后可能需要重新提供原游戏才能修复。') : '') +
      tr('现有项目和译文不受影响。'),
    positiveText:tr('确认删除'), negativeText:tr('取消'),
    async onPositiveClick() {
      try {
        await api.post('/api/backups/delete', {ids:items.map(r=>r.id), confirm_linked:linked})
        message.success(tr('已删除所选备份'))
      } catch (e) { toastError(message,e) }
      await refresh()
    },
  })
}
function repair(name: string) {
  const target = repairLinks.get(name)
  if (target) void router.push(target)
  else message.warning(tr('项目身份或版本已变化，请刷新项目列表'))
}
async function browse() {
  const dir = await pickDirectory()
  if (dir) source.value = dir
}
async function attach() {
  if (!project.value || (!source.value.trim() && !zip.value)) return
  const form = new FormData()
  form.append('game_dir',source.value.trim())
  form.append('version',label.value.trim())
  if (zip.value) form.append('file',zip.value)
  uploading.value = true
  try {
    await runJob(async () => {
      const result = await api.postForm<{job_id:string}>('/api/backups/attach/'+encodeURIComponent(project.value!),form)
      attachVisible.value = false
      zip.value = null
      source.value = label.value = ''
      return result
    }, refresh)
  } finally { uploading.value = false }
}

function formatLinks(names: string[]) {
  if (!names.length) return tr('无')
  return uiLocale.value.startsWith('zh') ? names.join('、')
    : new Intl.ListFormat(uiLocale.value, { type: 'unit' }).format(names)
}
</script>
<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header help-section="3" :title="tr('游戏备份')" />
        </template>
        <template #actions>
          <n-button v-if="data" size="small" :disabled="!chosen.length" type="error" secondary @click="remove(chosen)">{{ tr('删除所选 ·') }} {{ sum(chosen) }}</n-button>
          <n-button size="small" @click="refresh">{{ tr('刷新') }}</n-button>
          <n-button size="small" type="primary" @click="attachVisible = true">{{ tr('为项目补备份') }}</n-button>
        </template>
      </page-toolbar>
      <div v-if="data" class="page-filters">
        <n-input size="small" v-model:value="search" clearable :placeholder="tr('查找游戏、版本或项目')" class="backups-search" />
        <n-select size="small" v-model:value="filter" :options="options(['全部','当前使用','历史版本','可清理历史','未关联','损坏','缺失'])" class="backups-filter" />
        <n-select size="small" v-model:value="sort" :options="options(['时间','大小','游戏'])" class="backups-sort" />
        <n-checkbox :checked="!!rows.length && chosen.length === rows.length" @update:checked="v=>selected=v?rows.map(r=>r.id):[]">{{ tr('全选当前列表') }}</n-checkbox>
      </div>
    </template>
    <n-space v-if="data" vertical :size="16">
      <n-card size="small">
        <div class="metrics">
          <div>{{ tr('原游戏备份') }}<strong>{{ data.items.length }} {{ tr('份') }}</strong></div>
          <div>{{ tr('总占用') }}<strong>{{ sum(data.items) }}</strong></div>
          <div>{{ tr('未关联占用') }}<strong>{{ sum(data.items.filter(r => !r.current.length && !r.history.length)) }}</strong></div>
          <div>{{ tr('当前磁盘可用') }}<strong>{{ bytes(data.free) }}</strong></div>
        </div>
        <n-text depth="3" class="rt-field-hint rt-path-text">{{ tr('新备份位置 ·') }} {{ data.folder }}</n-text>
      </n-card>
      <n-text v-if="data.unreadable.length" type="warning" class="rt-path-text">{{ tr('无法读取以下项目，关联状态可能不完整：') }}{{ data.unreadable.join('、') }}</n-text>
      <n-empty v-if="!rows.length" :description="tr('没有符合条件的原游戏备份')" />
      <n-card v-for="r in rows" :key="r.id" size="small">
        <n-space align="center" wrap>
          <n-checkbox :checked="selected.includes(r.id)" @update:checked="v => selected = v ? [...selected,r.id] : selected.filter(id=>id!==r.id)" />
          <strong class="rt-path-text">{{ r.name }}</strong><n-text class="rt-path-text">{{ r.version }}</n-text>
          <n-tag size="small" :type="r.missing || r.verified===false ? 'error' : 'default'">{{ tr(status(r)) }}</n-tag>
          <n-text>{{ bytes(r.size) }}</n-text>
          <n-text depth="3" class="rt-fs12">{{ r.created.replace('T',' ') }} · {{ r.verified ? tr('上次校验通过') : r.verified === false ? tr('校验失败') : tr('未校验') }}</n-text>
        </n-space>
        <p class="backups-links rt-path-text">{{ tr('当前项目 ·') }} {{ formatLinks(r.current) }}　{{ tr('历史关联 ·') }} {{ formatLinks(r.history) }}</p>
        <n-text depth="3" class="rt-field-hint rt-path-text">{{ r.folder }}/{{ r.id }}.zip</n-text>
        <n-space wrap class="backups-actions">
          <n-button size="small" @click="runJob(()=>api.post('/api/backups/'+r.id+'/verify'),refresh)">{{ tr('校验') }}</n-button>
          <n-button v-if="isGui()" size="small" @click="openFolder(r.folder)">{{ tr('打开目录') }}</n-button>
          <n-button size="small" :disabled="r.missing || r.verified===false" @click="router.push({path:'/projects',query:{original:r.id}})">{{ tr('从备份建项') }}</n-button>
          <n-button v-for="name in r.current" :key="name" size="small" :disabled="r.missing || r.verified===false" @click="repair(name)">{{ tr('修复') }} {{ name }}</n-button>
          <n-button size="small" quaternary type="error" @click="remove([r])">{{ tr('删除') }}</n-button>
        </n-space>
      </n-card>
    </n-space>
    <n-modal :mask-closable="false" v-model:show="attachVisible" preset="card" :title="tr('为已有项目补备份')" style="inline-size: min(520px, 96vw)">
      <n-space vertical>
        <n-text class="rt-field-hint">{{ tr('请确认游戏与项目版本一致。将设为当前备份，原关联转为历史版本，不会重建项目。') }}</n-text>
        <n-select v-model:value="project" :options="projects.list.map(p => ({ label: p.name, value: p.name }))" :placeholder="tr('选择项目')" />
        <n-input v-model:value="label" :placeholder="tr('版本说明（可选）')" />
        <n-input-group v-if="!zip" class="backups-input-group"><n-input v-model:value="source" :placeholder="tr('原游戏目录')" /><n-button v-if="isGui()" @click="browse">{{ tr('浏览') }}</n-button></n-input-group>
        <n-button v-if="zip" size="small" @click="zip = null">{{ tr('清除 ZIP 选择') }}</n-button>
        <file-drop-select v-if="!source" v-model="zip" accept=".zip" :placeholder="tr('或选择原游戏 ZIP')" />
        <n-button :disabled="!project || (!source.trim() && !zip)" :loading="uploading" type="primary" @click="attach">{{ tr('备份并关联') }}</n-button>
      </n-space>
    </n-modal>
  </page-shell>
</template>
<style scoped>
.metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr));
  gap: var(--rt-space-4);
  margin-block-end: var(--rt-space-3);
  color: var(--rt-text2);
}
.metrics strong {
  display: block;
  font-size: 22px;
  color: var(--rt-text1);
  margin-block-start: var(--rt-space-1);
}
.backups-search { inline-size: min(220px, 100%); }
.backups-filter { inline-size: min(140px, 100%); }
.backups-sort { inline-size: min(110px, 100%); }
.backups-links { margin-block: var(--rt-space-2) var(--rt-space-1); }
.backups-actions { margin-block-start: var(--rt-space-2); }
.backups-input-group { inline-size: 100%; }
</style>
