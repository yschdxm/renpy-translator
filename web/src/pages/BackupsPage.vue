<script setup lang="ts">
import { computed, onActivated, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NCard, NCheckbox, NEmpty, NInput, NInputGroup, NModal, NSelect, NSpace, NTag, NText, useDialog, useMessage } from 'naive-ui'
import PageShell from '../components/PageShell.vue'
import PageHeader from '../components/PageHeader.vue'
import FileDropSelect from '../components/FileDropSelect.vue'
import { api, toastError } from '../api/client'
import { isGui, openFolder, pickDirectory } from '../api/native'
import { useJobTask } from '../composables/useJobTask'
import { bytes, status, type Inventory, type Original } from '../composables/preferences'
import { useProjectsStore } from '../stores/projects'
import { usePageActivation } from '../composables/pageActivation'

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
const options = (labels:string[]) => labels.map(value => ({label:value, value}))
async function refresh() {
  try {
    data.value = await api.get<Inventory>('/api/backups')
    selected.value = []
    await projects.refresh()
  } catch (e) { toastError(message,e) }
}
onActivated(refresh)
function remove(items: Original[]) {
  const linked = items.some(r => r.current.length || r.history.length) || !!data.value?.unreadable.length
  dialog.warning({
    maskClosable: false,
    title: '永久删除原游戏备份？',
    content: '将删除 ' + items.length + ' 份备份，预计释放 ' + sum(items) + '。' +
      (linked ? '存在关联项目或无法确认的关联，删除后可能需要重新提供原游戏才能修复。' : '') +
      '现有项目和译文不受影响。',
    positiveText:'确认删除', negativeText:'取消',
    async onPositiveClick() {
      try {
        await api.post('/api/backups/delete', {ids:items.map(r=>r.id), confirm_linked:linked})
        message.success('已删除所选备份')
      } catch (e) { toastError(message,e) }
      await refresh()
    },
  })
}
function repair(name: string) {
  void router.push({path:'/projects',query:{repair:name}})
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
</script>
<template>
  <page-shell>
    <template #head>
      <page-header title="游戏备份">
        <template #actions>
          <n-button size="small" @click="refresh">刷新</n-button>
          <n-button size="small" type="primary" @click="attachVisible = true">为项目补备份</n-button>
        </template>
      </page-header>
    </template>
    <n-space v-if="data" vertical :size="16">
      <n-card size="small">
        <div class="metrics">
          <div>原游戏备份<strong>{{ data.items.length }} 份</strong></div>
          <div>总占用<strong>{{ sum(data.items) }}</strong></div>
          <div>未关联占用<strong>{{ sum(data.items.filter(r => !r.current.length && !r.history.length)) }}</strong></div>
          <div>当前磁盘可用<strong>{{ bytes(data.free) }}</strong></div>
        </div>
        <n-text depth="3">新备份位置 · {{ data.folder }}</n-text>
      </n-card>
      <n-text v-if="data.unreadable.length" type="warning">无法读取以下项目，关联状态可能不完整：{{ data.unreadable.join('、') }}</n-text>
      <n-space align="center">
        <n-input v-model:value="search" clearable placeholder="查找游戏、版本或项目" style="width:200px" />
        <n-select v-model:value="filter" :options="options(['全部','当前使用','历史版本','可清理历史','未关联','损坏','缺失'])" style="width:135px" />
        <n-select v-model:value="sort" :options="options(['时间','大小','游戏'])" style="width:105px" />
        <n-checkbox :checked="!!rows.length && chosen.length === rows.length" @update:checked="v=>selected=v?rows.map(r=>r.id):[]">全选当前列表</n-checkbox>
        <n-button size="small" :disabled="!chosen.length" type="error" secondary @click="remove(chosen)">删除所选 · {{ sum(chosen) }}</n-button>
      </n-space>
      <n-empty v-if="!rows.length" description="没有符合条件的原游戏备份" />
      <n-card v-for="r in rows" :key="r.id" size="small">
        <n-space align="center">
          <n-checkbox :checked="selected.includes(r.id)" @update:checked="v => selected = v ? [...selected,r.id] : selected.filter(id=>id!==r.id)" />
          <strong>{{ r.name }}</strong><n-text>{{ r.version }}</n-text>
          <n-tag size="small" :type="r.missing || r.verified===false ? 'error' : 'default'">{{ status(r) }}</n-tag>
          <n-text>{{ bytes(r.size) }}</n-text>
          <n-text depth="3">{{ r.created.replace('T',' ') }} · {{ r.verified ? '上次校验通过' : r.verified === false ? '校验失败' : '未校验' }}</n-text>
        </n-space>
        <p>当前项目 · {{ r.current.join('、') || '无' }}　历史关联 · {{ r.history.join('、') || '无' }}</p>
        <n-text depth="3" style="overflow-wrap:anywhere">{{ r.folder }}/{{ r.id }}.zip</n-text>
        <n-space style="margin-top:10px">
          <n-button size="small" @click="runJob(()=>api.post('/api/backups/'+r.id+'/verify'),refresh)">校验</n-button>
          <n-button v-if="isGui()" size="small" @click="openFolder(r.folder)">打开目录</n-button>
          <n-button size="small" :disabled="r.missing || r.verified===false" @click="router.push({path:'/projects',query:{original:r.id}})">从备份建项</n-button>
          <n-button v-for="name in r.current" :key="name" size="small" :disabled="r.missing || r.verified===false" @click="repair(name)">修复 {{ name }}</n-button>
          <n-button size="small" quaternary type="error" @click="remove([r])">删除</n-button>
        </n-space>
      </n-card>
    </n-space>
    <n-modal :mask-closable="false" v-model:show="attachVisible" preset="card" title="为已有项目补备份" style="width:min(520px,95vw)">
      <n-space vertical>
        <n-text>请确认游戏与项目版本一致。将设为当前备份，原关联转为历史版本，不会重建项目。</n-text>
        <n-select v-model:value="project" :options="options(projects.list.map(p=>p.name))" placeholder="选择项目" />
        <n-input v-model:value="label" placeholder="版本说明（可选）" />
        <n-input-group v-if="!zip"><n-input v-model:value="source" placeholder="原游戏目录" /><n-button v-if="isGui()" @click="browse">浏览</n-button></n-input-group>
        <n-button v-if="zip" size="small" @click="zip = null">清除 ZIP 选择</n-button>
        <file-drop-select v-if="!source" v-model="zip" accept=".zip" placeholder="或选择原游戏 ZIP" />
        <n-button :disabled="!project || (!source.trim() && !zip)" :loading="uploading" type="primary" @click="attach">备份并关联</n-button>
      </n-space>
    </n-modal>
  </page-shell>
</template>
<style scoped>
.metrics { display:grid; grid-template-columns:repeat(4,1fr); gap:16px; margin-bottom:12px; color:var(--rt-text2) }
.metrics strong { display:block; font-size:22px; color:var(--rt-text1); margin-top:5px }
</style>
