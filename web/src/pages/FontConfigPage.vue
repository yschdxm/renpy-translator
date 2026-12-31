<script setup lang="ts">
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import { scopedUrl } from "../workspace"
import { tr } from '../i18n'
/** 字体配置页：默认替换字体 + 每个检测到的字体单独替换或不替换，原字体与
 *  替换后的字体都带预览。配置保存在项目里，导出游戏时生成字体替换表。
 */
import { computed, onActivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert, NButton, NCard, NEmpty, NSelect, NSpace, NSpin, NTag, NText,
  useMessage,
} from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import FontPreview from '../components/FontPreview.vue'
import { fontSampleFor, type FontTargetInfo } from '../composables/useFontFace'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import {
  CHOICE_DEFAULT, CHOICE_KEEP, choiceOf, replacementsOf,
} from '../lib/fontConfig'

interface DetectedFont {
  version?: string
  id: string
  name: string
  path: string
  source: 'engine' | 'file' | 'rpa'
  archive: string | null
  preview: boolean
  has_file?: boolean
}

interface FontEntry {
  version?: string
  name: string
  size: number
  format: string
  source: 'data' | 'app'
}

interface FontConfig {
  revision?: string
  detected: DetectedFont[]
  software: FontEntry[]
  default: string
  replacements: Record<string, string | null>
  target?: FontTargetInfo
  source_locale?: string | null
}

const SOURCE_LABEL: Record<DetectedFont['source'], string> = {
  engine: '引擎内置',
  file: '游戏文件',
  rpa: '游戏包',
}

const message = useMessage()
const router = useRouter()

const detected = ref<DetectedFont[]>([])
const software = ref<FontEntry[]>([])
const defaultFont = ref('')
const choices = ref<Record<string, string>>({})
const targetInfo = ref<FontTargetInfo | null>(null)
const sourceLocale = ref<string | null>(null)
const targetSample = computed(() => fontSampleFor(targetInfo.value))
const failed = ref(false)
const loading = ref(false)
const saving = ref(false)
const loaded = ref(false)
const savedSnapshot = ref('')
const revision = ref<string>()
type Draft = { revision?: string; font: string; choices: Record<string,string> }
let restore = readDraft<Draft>('font-config')
const stale = ref(false)
const comparison = ref<FontConfig>()
function localDraft(): Draft {
  return {revision:revision.value, font:defaultFont.value, choices:{...choices.value}}
}
function versioned(url: string, version?: string) {
  return version ? url + (url.includes('?') ? '&' : '?') + 'v=' + version : url
}
function fontVersion(name: string) {
  return software.value.find(entry => entry.name === name)?.version
}

let inflight: Promise<void> | null = null

function softwareFontUrl(name: string): string | null {
  return name ? versioned(`/api/fonts/${encodeURIComponent(name)}/file`, fontVersion(name)) : null
}

/** 浏览器解析不了字体时改用的引擎渲染预览图 */
function softwarePreviewUrl(name: string): string | null {
  return name ? versioned(`/api/fonts/${encodeURIComponent(name)}/preview`, fontVersion(name)) : null
}

function detectedFontUrl(font: DetectedFont): string | null {
  return font.preview
    ? versioned(scopedUrl(`/api/current/fonts/file?id=${encodeURIComponent(font.id)}`), font.version)
    : null
}

function detectedPreviewUrl(font: DetectedFont): string | null {
  // 旧服务只提供浏览器预览能力，TTC 仍可由后端渲染。
  if (!(font.has_file ?? (font.preview || font.name.toLowerCase().endsWith('.ttc')))) return null
  return versioned(scopedUrl(`/api/current/fonts/preview?id=${encodeURIComponent(font.id)}`), font.version)
}

function apply(cfg: FontConfig, local?: Draft) {
  stale.value = false
  comparison.value = undefined
  revision.value = cfg.revision
  detected.value = cfg.detected
  software.value = cfg.software
  defaultFont.value = cfg.default
  targetInfo.value = cfg.target || { locale: 'zh-Hans' }
  sourceLocale.value = cfg.source_locale ?? null
  const next: Record<string, string> = {}
  for (const f of cfg.detected) next[f.id] = choiceOf(f.id, cfg.replacements)
  choices.value = next
  loaded.value = true
  savedSnapshot.value = JSON.stringify([cfg.default, next])
  if (local) {
    defaultFont.value = local.font
    choices.value = {...next, ...local.choices}
    stale.value = local.revision !== cfg.revision
    if (stale.value) comparison.value = cfg
    revision.value = local.revision
  }
}

function refresh(): Promise<void> {
  if (inflight) return inflight
  loading.value = true
  inflight = (async () => {
    try {
      const cfg = await api.get<FontConfig>('/api/current/fonts')
      apply(cfg, restore ?? (dirty.value || stale.value ? localDraft() : undefined))
      restore = undefined
      failed.value = false
    } catch (e) {
      failed.value = true
      toastError(message, e)
    } finally {
      loading.value = false
      inflight = null
    }
  })()
  return inflight
}

const dirty = computed(
  () => loaded.value
    && JSON.stringify([defaultFont.value, choices.value]) !== savedSnapshot.value)

watch([defaultFont, choices, dirty, stale], () => {
  if (!loaded.value || stale.value) return
  writeDraft('font-config', dirty.value ? localDraft() : null, dirty.value)
}, { deep: true })
function discard() {
  if (comparison.value && !loading.value) apply(comparison.value)
}
function reapply() {
  const cfg = comparison.value
  if (!cfg?.revision || loading.value) return
  const local = localDraft()
  // Keep new fonts at their current setting. Never apply a missing row's
  // replacement to another font by position or by display name.
  const entries = cfg.detected.map(f => [f.id, local.choices[f.id] ?? choiceOf(f.id,cfg.replacements)])
  apply(cfg, {...local, revision:cfg.revision, choices:Object.fromEntries(entries)})
}
function displayChoice(value?: string) {
  if (value === CHOICE_KEEP) return tr('不替换')
  if (value === CHOICE_DEFAULT) return tr('跟随默认字体')
  return value || tr('未设置')
}
const differences = computed(() => {
  const cfg = comparison.value
  if (!cfg) return []
  const list = [{label:tr('默认替换字体'), current:cfg.default, draft:defaultFont.value}]
  const names = new Map(cfg.detected.map(f => [f.id, f.path || f.name]))
  for (const [id,draft] of Object.entries(choices.value)) {
    const current = names.has(id) ? choiceOf(id,cfg.replacements) : ''
    list.push({label:names.get(id) || id, current, draft})
  }
  return list.filter(row => row.current !== row.draft)
})

const softwareOptions = computed(
  () => software.value.map((f) => ({ label: f.name, value: f.name })))

const defaultLabel = computed(
  () => (defaultFont.value ? `${tr('跟随默认字体（')}${defaultFont.value}）` : tr('跟随默认字体')))

function optionsFor(): { label: string; value: string }[] {
  return [
    { label: defaultLabel.value, value: CHOICE_DEFAULT },
    { get label() { return tr('不替换') }, value: CHOICE_KEEP },
    ...softwareOptions.value,
  ]
}

const rowOptions = computed(optionsFor)

function replacementName(id: string): string {
  const choice = choices.value[id] ?? CHOICE_DEFAULT
  if (choice === CHOICE_KEEP) return ''
  return choice === CHOICE_DEFAULT ? defaultFont.value : choice
}

function replacementUrl(id: string): string | null {
  return softwareFontUrl(replacementName(id))
}

function replacementPreviewUrl(id: string): string | null {
  return softwarePreviewUrl(replacementName(id))
}

function isKept(id: string): boolean {
  return choices.value[id] === CHOICE_KEEP
}

async function save() {
  if (saving.value || loading.value || stale.value || !dirty.value) return
  const before = JSON.stringify([defaultFont.value, choices.value])
  saving.value = true
  try {
    const rows = detected.value.map((f) => ({
      id: f.id, choice: choices.value[f.id] ?? CHOICE_DEFAULT,
    }))
    const cfg = await api.put<FontConfig>('/api/current/fonts', {
      default: defaultFont.value || null,
      replacements: replacementsOf(rows),
      ...(revision.value ? {expected_revision: revision.value} : {}),
    })
    if (JSON.stringify([defaultFont.value, choices.value]) === before) apply(cfg)
    else {
      revision.value = cfg.revision
      savedSnapshot.value = before
      writeDraft('font-config', {revision: cfg.revision, font: defaultFont.value, choices: {...choices.value}}, true)
    }
    toastOk(message, tr('字体配置已保存，重新导出后生效'))
  } catch (e) {
    if ((e as {code?:string})?.code === 'FONT_CONFLICT') {
      stale.value = true
      await refresh()
    }
    toastError(message, e)
  } finally {
    saving.value = false
  }
}

onMounted(refresh)
// 页面实例被外壳缓存：离开期间软件内字体可能变过，回来时重新读取；
// 有未保存的修改时不覆盖
onActivated(() => {
  if (!dirty.value && !saving.value) refresh()
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('字体配置')" help-section="18" />
        </template>
        <template #actions>
          <n-button v-if="stale" size="small" type="warning" :disabled="!comparison || loading" @click="discard">{{ tr('放弃草稿并重新加载') }}</n-button>
          <n-button size="small" type="primary" :disabled="!dirty || stale || loading" :loading="saving"
                    @click="save">{{ tr('保存配置') }}</n-button>
        </template>
        <template #refresh><page-refresh :failed="failed" :loading="loading" :disabled="saving" @refresh="refresh" /></template>
      </page-toolbar>
    </template>

    <n-spin v-if="loaded || !failed" :show="loading">
      <n-alert v-if="stale" role="alert" type="warning" style="margin-bottom: 16px">
        {{ tr('保存版本已变化，已保留原草稿，请先对照差异再保存。') }}
        <div v-for="(row, i) in differences" :key="i" style="overflow-wrap: anywhere">
          {{ row.label }} · {{ tr('当前使用') }} {{ displayChoice(row.current) }}
          → {{ tr('草稿') }} {{ displayChoice(row.draft) }}
        </div>
        <n-button size="small" :disabled="!comparison?.revision || loading" @click="reapply">{{ tr('应用修改') }}</n-button>
      </n-alert>
      <n-alert v-if="loaded && !software.length" type="warning" style="margin-bottom: 16px">
        <n-space align="center">
          <n-text class="rt-fs13">
            {{ tr('软件内还没有字体，无法替换游戏字体。请先添加字体。') }}
          </n-text>
          <n-button size="small" @click="router.push('/fonts')">{{ tr('去添加') }}</n-button>
        </n-space>
      </n-alert>

      <n-alert v-if="targetInfo && targetSample.riskNote" type="warning" style="margin-bottom: 16px" data-testid="font-config-risk">
        {{ targetSample.riskNote }}
      </n-alert>

      <n-card size="small" :title="tr('默认替换字体')" style="margin-bottom: 16px">
        <n-space vertical :size="10">
          <n-text depth="3" class="rt-fs12">
            {{ tr('导出游戏时，检测到的每个字体默认都换成这个字体。下面可以单独调整。') }}
          </n-text>
          <n-select v-model:value="defaultFont" :options="softwareOptions" :disabled="stale"
                    :placeholder="tr('软件内没有字体')" style="width: min(360px, 100%)" />
          <font-preview v-if="defaultFont" :src="softwareFontUrl(defaultFont)"
                        :fallback-src="softwarePreviewUrl(defaultFont)"
                        :target="targetInfo" :source-locale="sourceLocale" />
        </n-space>
      </n-card>

      <n-card size="small" :title="tr('检测到的字体')">
        <n-empty v-if="!detected.length" :description="tr('没有检测到字体')" />
        <div v-else class="font-rows">
          <div class="font-row font-row--head">
            <span>{{ tr('字体') }}</span>
            <span>{{ tr('原字体') }}</span>
            <span>{{ tr('替换为') }}</span>
            <span>{{ tr('替换后') }}</span>
          </div>
          <div v-for="f in detected" :key="f.id" class="font-row">
            <div class="font-row__info">
              <n-text class="font-row__name" :title="f.name">{{ f.name }}</n-text>
              <n-space :size="6" align="center" wrap>
                <n-tag size="small" :bordered="false"
                       :type="f.source === 'engine' ? 'default' : 'info'">
                  {{ tr(SOURCE_LABEL[f.source]) }}
                </n-tag>
                <n-text v-if="f.archive" depth="3" class="rt-fs12">
                  {{ f.archive }}
                </n-text>
              </n-space>
              <n-text v-if="f.path !== f.name" depth="3" class="font-row__path"
                      :title="f.path">{{ f.path }}</n-text>
            </div>
            <font-preview :src="detectedFontUrl(f)" :available="f.preview"
                          :fallback-src="detectedPreviewUrl(f)"
                          :target="targetInfo" :source-locale="sourceLocale" />
            <n-select v-model:value="choices[f.id]" :options="rowOptions" :disabled="stale" size="small" />
            <n-text v-if="isKept(f.id)" depth="3" class="rt-fs12">
              {{ tr('保持游戏原字体') }}
            </n-text>
            <font-preview v-else :src="replacementUrl(f.id)"
                          :fallback-src="replacementPreviewUrl(f.id)"
                          :target="targetInfo" :source-locale="sourceLocale" />
          </div>
        </div>
      </n-card>

      <n-text v-if="dirty" depth="3" style="font-size: 12px; display: block; margin-top: 12px">
        {{ tr('有未保存的修改。保存后重新导出游戏，字体替换才会生效。') }}
      </n-text>
    </n-spin>
  </page-shell>
</template>

<style scoped>
.font-rows {
  display: flex;
  flex-direction: column;
}
.font-row {
  display: grid;
  grid-template-columns: minmax(160px, 1fr) minmax(200px, 1.4fr) minmax(200px, 1fr) minmax(200px, 1.4fr);
  gap: var(--rt-space-4);
  align-items: center;
  padding: var(--rt-space-3) 0;
  border-bottom: 1px solid var(--rt-border);
}
.font-row:last-child { border-bottom: none; }
.font-row--head {
  padding-top: 0;
  font-size: var(--rt-fs-xs);
  color: var(--rt-text3);
}
.font-row__info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.font-row__name {
  font-size: var(--rt-fs-sm);
  font-weight: 600;
  overflow-wrap: anywhere;
}
.font-row__path {
  font-size: var(--rt-fs-xs);
  overflow-wrap: anywhere;
}
@media (max-width: 1100px) {
  .font-row--head { display: none; }
  .font-row {
    grid-template-columns: 1fr;
    gap: var(--rt-space-2);
  }
}
</style>
