<script setup lang="ts">
import { tr } from '../i18n'
/** 同名冲突逐条修订对话框：术语表/人名表与已译条目同名且译名不同，导出以
 *  条目译文为准。行内改条目译文（保存 / AI 重译）或术语、人名译名（保存）；
 *  每次落库后重拉清单——两侧译名一致即不再是冲突，自动从清单消失。 */
import { computed, ref, watch } from 'vue'
import {
  NButton, NEmpty, NInput, NModal, NPagination, NSpace, NSpin, NTag, NText,
  useMessage,
} from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'

export interface OverrideConflict {
  kind: string
  label: string
  original: string
  entry: string
  injected: string
  entry_kind?: string
  entry_id?: number
  variable?: string
  term_type?: string
  source?: string
}

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{
  'update:show': [boolean]
  changed: []
}>()

const message = useMessage()

interface Row extends OverrideConflict {
  draftEntry: string
  draftInjected: string
  busy: boolean
}

const rows = ref<Row[]>([])
const loading = ref(false)

// ---- 分页（冲突可能上百条，全渲染会卡） ----
const page = ref(1)
const pageSize = 20
const pageRows = computed(() =>
  rows.value.slice((page.value - 1) * pageSize, page.value * pageSize))
const pageCount = computed(() =>
  Math.max(1, Math.ceil(rows.value.length / pageSize)))

async function load(keepPage = false) {
  loading.value = true
  try {
    const data = await api.get<{ rows: OverrideConflict[] }>(
      '/api/current/export/override-conflicts')
    rows.value = data.rows.map((r) => ({
      ...r, draftEntry: r.entry, draftInjected: r.injected, busy: false,
    }))
    page.value = keepPage ? Math.min(page.value, pageCount.value) : 1
  } catch (e) {
    toastError(message, e)
  } finally {
    loading.value = false
  }
}

watch(() => props.show, (v) => { if (v) load() })

/** 条目 id 必须是正整数，否则请求会打到 /texts/{kind}/undefined */
function canEditEntry(r: OverrideConflict) {
  return Boolean(r.entry_kind && r.entry_id)
}

function entryUrl(r: OverrideConflict) {
  return `/api/current/texts/${r.entry_kind}/${r.entry_id}`
}

async function saveEntry(r: Row) {
  const value = r.draftEntry.trim()
  if (!value || r.busy || !canEditEntry(r)) return
  r.busy = true
  try {
    await api.patch(entryUrl(r), { translated_text: value })
    toastOk(message, tr('条目译文已保存'))
    await load(true)
    emit('changed')
  } catch (e) {
    toastError(message, e)
  } finally {
    r.busy = false
  }
}

async function translateEntry(r: Row) {
  if (r.busy || !canEditEntry(r)) return
  r.busy = true
  try {
    await api.post(`${entryUrl(r)}/translate`)
    toastOk(message, tr('AI 重译已保存'))
    await load(true)
    emit('changed')
  } catch (e) {
    toastError(message, e)
  } finally {
    r.busy = false
  }
}

async function saveInjected(r: Row) {
  const value = r.draftInjected.trim()
  if (!value || r.busy) return
  r.busy = true
  try {
    if (r.kind === 'name') {
      await api.patch(`/api/current/names/${encodeURIComponent(r.original)}`,
        { cn_name: value, variable: r.variable ?? '' })
    } else {
      await api.patch(`/api/current/glossary/${encodeURIComponent(r.original)}`,
        { cn_term: value, term_type: r.term_type || 'other' })
    }
    toastOk(message, `${tr(r.label || '')}${tr('译名已保存')}`)
    await load(true)
    emit('changed')
  } catch (e) {
    toastError(message, e)
  } finally {
    r.busy = false
  }
}
</script>

<template>
  <n-modal
    :show="show" preset="card" style="width: min(900px, 96vw)"
    :title="tr('修订同名冲突')" :mask-closable="false"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <n-space vertical size="medium">
      <n-text depth="3" style="font-size: 12px">
        {{ tr('以下参考译文与同原文的条目译文不同，导出以条目译文为准。可以编辑任一侧并保存，也可让 AI 重译条目。两侧一致后，该行会从清单移除。') }}
      </n-text>

      <n-spin :show="loading">
        <n-empty
          v-if="!loading && rows.length === 0"
          :description="tr('没有同名冲突，可以直接导出')"
        />
        <div v-else class="modal-scroll">
        <n-space vertical size="medium">
          <div
            v-for="(r, i) in pageRows" :key="`${r.kind}:${r.original}:${i}`"
            style="border: 1px solid var(--rt-border); border-radius: var(--rt-radius-md); padding: 10px"
          >
            <n-space align="center" size="small" style="margin-bottom: 6px">
              <n-tag size="small" :type="r.kind === 'name' ? 'info' : 'default'">
                {{ tr(r.label || '') }}
              </n-tag>
              <n-text depth="3" style="font-size: 12px">{{ r.original }}</n-text>
            </n-space>
            <n-space align="center" size="small" style="margin-bottom: 6px">
              <n-text depth="3" style="font-size: 12px">{{ tr('条目译文') }}</n-text>
              <n-input
                v-model:value="r.draftEntry" size="small" style="min-width: 480px"
                :disabled="r.busy"
              />
              <n-button
                size="small" type="primary" :loading="r.busy"
                :disabled="!canEditEntry(r) || !r.draftEntry.trim()"
                @click="saveEntry(r)"
              >{{ tr('保存') }}</n-button>
              <n-button
                size="small" :disabled="!canEditEntry(r) || r.busy"
                @click="translateEntry(r)"
              >{{ tr('AI 重译') }}</n-button>
            </n-space>
            <n-space align="center" size="small">
              <n-text depth="3" style="font-size: 12px">{{ tr(r.label || '') }}{{ tr('译名') }}</n-text>
              <n-input
                v-model:value="r.draftInjected" size="small" style="min-width: 480px"
                :disabled="r.busy"
              />
              <n-button
                size="small" type="primary" :loading="r.busy"
                :disabled="!r.draftInjected.trim()"
                @click="saveInjected(r)"
              >{{ tr('保存') }}</n-button>
            </n-space>
          </div>
        </n-space>
        </div>
        <n-space justify="center" style="margin-top: 8px">
          <n-pagination
            v-if="pageCount > 1" v-model:page="page" :page-count="pageCount"
            size="small"
          />
        </n-space>
      </n-spin>
    </n-space>
  </n-modal>
</template>
