<script setup lang="ts">
import { tr } from '../i18n'
/** 字体配置页：默认替换字体 + 每个检测到的字体单独替换或不替换，原字体与
 *  替换后的字体都带预览。配置保存在项目里，导出游戏时生成字体替换表。
 */
import { computed, onActivated, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert, NButton, NCard, NEmpty, NSelect, NSpace, NSpin, NTag, NText,
  useMessage,
} from 'naive-ui'
import { RefreshOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import FontPreview from '../components/FontPreview.vue'
import { fontSampleFor, type FontTargetInfo } from '../composables/useFontFace'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import {
  CHOICE_DEFAULT, CHOICE_KEEP, choiceOf, replacementsOf,
} from '../lib/fontConfig'

interface DetectedFont {
  id: string
  name: string
  path: string
  source: 'engine' | 'file' | 'rpa'
  archive: string | null
  preview: boolean
  has_file?: boolean
}

interface FontEntry {
  name: string
  size: number
  format: string
  source: 'data' | 'app'
}

interface FontConfig {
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
const loading = ref(false)
const saving = ref(false)
const loaded = ref(false)
const savedSnapshot = ref('')

let inflight: Promise<void> | null = null

function softwareFontUrl(name: string): string | null {
  return name ? `/api/fonts/${encodeURIComponent(name)}/file` : null
}

/** 浏览器解析不了字体时改用的引擎渲染预览图 */
function softwarePreviewUrl(name: string): string | null {
  return name ? `/api/fonts/${encodeURIComponent(name)}/preview` : null
}

function detectedFontUrl(font: DetectedFont): string | null {
  return font.preview
    ? `/api/current/fonts/file?id=${encodeURIComponent(font.id)}`
    : null
}

function detectedPreviewUrl(font: DetectedFont): string | null {
  // 旧服务只提供浏览器预览能力，TTC 仍可由后端渲染。
  if (!(font.has_file ?? (font.preview || font.name.toLowerCase().endsWith('.ttc')))) return null
  return `/api/current/fonts/preview?id=${encodeURIComponent(font.id)}`
}

function apply(cfg: FontConfig) {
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
}

function refresh(): Promise<void> {
  if (inflight) return inflight
  loading.value = true
  inflight = (async () => {
    try {
      apply(await api.get<FontConfig>('/api/current/fonts'))
    } catch (e) {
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
  saving.value = true
  try {
    const rows = detected.value.map((f) => ({
      id: f.id, choice: choices.value[f.id] ?? CHOICE_DEFAULT,
    }))
    const cfg = await api.put<FontConfig>('/api/current/fonts', {
      default: defaultFont.value || null,
      replacements: replacementsOf(rows),
    })
    apply(cfg)
    toastOk(message, tr('字体配置已保存，重新导出后生效'))
  } catch (e) {
    toastError(message, e)
  } finally {
    saving.value = false
  }
}

onMounted(refresh)
// 页面实例被外壳缓存：离开期间软件内字体可能变过，回来时重新读取；
// 有未保存的修改时不覆盖
onActivated(() => {
  if (!dirty.value) refresh()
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
          <n-button size="small" type="primary" :disabled="!dirty" :loading="saving"
                    @click="save">{{ tr('保存配置') }}</n-button>
          <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)"
                    :title="tr('刷新')" :aria-label="tr('刷新')" @click="refresh" />
        </template>
      </page-toolbar>
    </template>

    <n-spin :show="loading">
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
          <n-select v-model:value="defaultFont" :options="softwareOptions"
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
            <n-select v-model:value="choices[f.id]" :options="rowOptions" size="small" />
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
