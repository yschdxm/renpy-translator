<script setup lang="ts">
import QualitySummary from '../components/QualitySummary.vue'
import type { QualitySummary as Summary } from '../lib/quality'
import { tr, uiLocale } from '../i18n'
import { computed, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import {
  NAlert, NButton, NCard, NCheckbox, NCheckboxGroup, NEmpty, NForm, NFormItem,
  NIcon, NInput, NInputNumber, NRadio, NRadioGroup, NSpin, useMessage,
} from 'naive-ui'
import { ArchiveOutline, FolderOpenOutline, PlayOutline, RefreshOutline } from '@vicons/ionicons5'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import { api, toastError } from '../api/client'
import { renderIcon } from '../components/icons'
import OverrideConflictsAlert, { type OverrideConflict } from '../components/OverrideConflictsAlert.vue'
import OverrideConflictsDialog from '../components/OverrideConflictsDialog.vue'
import FontPreview from '../components/FontPreview.vue'
import ProgressLine from '../components/ProgressLine.vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PersistentConfirm from '../components/PersistentConfirm.vue'
import { useJobTask } from '../composables/useJobTask'
import { fontSampleFor } from '../composables/useFontFace'
import { useSessionStore } from '../stores/session'
import { usePageScroll } from '../composables/usePageScroll'
import {
  defaultModeLabel, disabledReasons, isModeEnabled, modeHint, resolveMode,
  type LanguageSwitchMode, type TranslationTarget,
} from '../lib/languageSwitch'

const message = useMessage()
const { runJob, isRunning, showProgress, activeJob } = useJobTask()
const session = useSessionStore()

interface ExportFontPreview {
  name?: string
  src?: string | null
  fallback_src?: string | null
  coverage?: 'covered' | 'missing' | 'unverified' | 'unknown'
  missing_chars?: string[]
}

interface ExportInfo {
  dialogue: { total: number; translated: number }
  ui: { total: number; translated: number }
  names: { total: number; translated: number }
  total: number
  translated: number
  percent: number
  quality?: Summary
  player_name_warnings?: string[]
  markup_issues: { count: number }
  override_conflicts: { count: number; samples: OverrideConflict[] }
  exports_dir: string
  has_shell: boolean
  source_platform?: string
  legacy_no_backup: boolean
  /** 游戏里有没有可注入内嵌语言按钮的设置界面 */
  language_inline_available: boolean
  /** 游戏是否自带语言切换按钮 */
  language_native_switch: boolean
  /** 项目固定目标语言 */
  target?: TranslationTarget
  /** 可选：后端提供的当前默认字体预览与缺字覆盖状态 */
  font_preview?: ExportFontPreview | null
}

const info = ref<ExportInfo | null>(null)
const showConflictsDialog = ref(false)
/** macOS 项目导出带 .app 壳（默认带；无壳项目此值无意义） */
const withShell = ref(true)
const platforms = [
  { id: 'pc', name: 'PC', format: 'Windows + Linux x86_64 · ZIP' },
  { id: 'mac', name: 'macOS', format: '.app ZIP' },
  { id: 'android', name: 'Android', format: 'APK / ZIP (≥ 2 GB)' },
] as const
function packageLabel(p: typeof platforms[number]) {
  return p.name + (p.id === 'android' ? ' · APK / XAPK / APKS' : ' · ZIP')
}
const mode = ref<'original' | 'platform'>('original')
const targets = ref<string[]>([])
// 切换方式时保留本项目草稿，预览、校验和请求只取当前生效的目标。
const selected = computed(() => platforms.filter(p => mode.value === 'platform' && targets.value.includes(p.id)))
const android = computed(() => selected.value.some(p => p.id === 'android'))
const emptySelection = computed(() => mode.value === 'platform' && !selected.value.length)
const loading = ref(true)
const failed = ref(false)
const canExport = computed(() => !!info.value && !loading.value && !failed.value && !isRunning.value && !emptySelection.value)
const supplements = ref<Record<string, string>>({})
const androidPackage = ref('')
const identity = ref('default')
const sdkLicense = ref(false)
const previousVersion = ref<number | null>(null)
/** 语言切换方式：default 只默认目标语言 / float 浮标 / inline 内嵌按钮 */
const languageSwitch = ref<LanguageSwitchMode>('default')

// Only form values move between windows. A license acceptance belongs to the
// current dialog and must never be imported from storage or another document.
function exportForm() {
  return {
    mode:mode.value, targets:[...targets.value], shell:withShell.value, language:languageSwitch.value,
    supplements:{...supplements.value}, package:androidPackage.value,
    identity:identity.value, previous:previousVersion.value,
  }
}
let restored = readDraft<ReturnType<typeof exportForm>>('export')
if (restored && Array.isArray(restored.targets)) {
  mode.value = restored.mode === 'platform' ? 'platform' : 'original'
  const selectedIds = restored.targets
  targets.value = platforms.filter(p => selectedIds.includes(p.id)).map(p => p.id)
  withShell.value = restored.shell !== false
  languageSwitch.value = restored.language
  androidPackage.value = typeof restored.package === 'string' ? restored.package : ''
  identity.value = typeof restored.identity === 'string' ? restored.identity : 'default'
  previousVersion.value = Number.isInteger(restored.previous) ? restored.previous : null
  for (const {id} of platforms) {
    const path = restored.supplements?.[id]
    if (typeof path === 'string') supplements.value[id] = path
  }
}
watch(exportForm, value => writeDraft('export', value, false), {flush:'sync'})

const defaultSwitchLabel = computed(() => defaultModeLabel(info.value ?? undefined))
const targetLabel = computed(() => {
  const target = info.value?.target
  if (!target) return ''
  const localized = target.locale
    ? new Intl.DisplayNames([uiLocale.value], { type: 'language', fallback: 'none' }).of(target.locale)
    : undefined
  return localized || tr(target.name) || target.native || target.locale
})
const fontSample = computed(() => fontSampleFor(info.value?.target))
const fontPreview = computed(() => info.value?.font_preview)
const missingFontChars = computed(() => fontPreview.value?.missing_chars || [])
const hasFontCoverageGap = computed(() =>
  fontPreview.value?.coverage === 'missing' || missingFontChars.value.length > 0)
const hasUnverifiedFont = computed(() =>
  !fontPreview.value?.fallback_src || fontPreview.value.coverage !== 'covered')

const languageHint = computed(() =>
  info.value ? modeHint(languageSwitch.value, info.value) : '')
const languageReasons = computed(() =>
  info.value ? disabledReasons(info.value) : [])

/** 未翻译条数（>0 时导出前弹确认提醒） */
const untranslated = computed(() =>
  info.value ? info.value.total - info.value.translated : 0)

const progressRows = computed(() => [
  { name: tr('对话翻译:'), path: '/dialogue', stats: info.value?.dialogue },
  { name: tr('字符串翻译:'), path: '/strings', stats: info.value?.ui },
  { name: tr('人名翻译:'), path: '/names', stats: info.value?.names },
])
const actionLabel = computed(() => tr('开始导出') + (selected.value.length ? ' (' + selected.value.length + ')' : ''))
const originalName = computed(() => session.currentProject + '-translated.zip')
const outputNames = computed(() => selected.value.map(p => p.name).join(' · ') || originalName.value)
const languageSummary = computed(() => {
  if (info.value?.language_native_switch) return tr('沿用游戏自带的语言切换按钮，不添加任何内容')
  if (languageSwitch.value === 'default') return defaultSwitchLabel.value
  return languageSwitch.value === 'float' ? tr('浮标') : tr('内嵌按钮')
})
let infoRequest: AbortController | undefined

async function load() {
  infoRequest?.abort()
  const request = new AbortController()
  infoRequest = request
  loading.value = true
  failed.value = false
  const project = session.currentProject
  try {
    const result = await api.get<ExportInfo>('/api/current/export/info', request.signal)
    if (request.signal.aborted || project !== session.currentProject) return
    // 即使冲突已由其他窗口解决，也须提供原草稿的复制与丢弃入口。
    if (!info.value && readDraft<unknown[]>('export.conflicts')?.length) showConflictsDialog.value = true
    if (!restored && !info.value && result.source_platform === 'android') {
      mode.value = 'platform'
      targets.value = ['android']
    }
    info.value = result
    // 当前选择在这个游戏里不可用（切换项目、刷新后）：退到可用项
    languageSwitch.value = resolveMode(languageSwitch.value, info.value)
  } catch (e) {
    if (request.signal.aborted || project !== session.currentProject) return
    failed.value = true
    if (info.value) info.value = { ...info.value, font_preview: null }
    toastError(message, e)
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}

async function startExport() {
  if (!canExport.value) return false
  const project = session.currentProject
  const ids = selected.value.map(p => p.id)
  const originals = Object.fromEntries(ids.filter(t => supplements.value[t]?.trim())
    .map(t => [t, supplements.value[t].trim()]))
  const body = {
    shell: withShell.value, language_switch: languageSwitch.value,
    ...(ids.length ? { targets: ids } : {}),
    ...(Object.keys(originals).length ? { supplements: originals } : {}),
    ...(android.value ? { android: {
      package: androidPackage.value.trim(), identity: identity.value.trim(),
      license: sdkLicense.value, previous_version: previousVersion.value ?? 0,
    } } : {}),
  }
  await runJob(() => api.post('/api/current/export/game', body), () => {
    if (project === session.currentProject && !infoRequest?.signal.aborted) return load()
  })
}

async function revealExports() {
  try {
    await api.post(
      `/api/projects/${encodeURIComponent(session.currentProject)}/packages/reveal`)
  } catch (e) {
    toastError(message, e)
  }
}

onMounted(load)
watch(() => session.currentProject, (project) => {
  restored = undefined
  infoRequest?.abort()
  info.value = null
  mode.value = 'original'
  languageSwitch.value = 'default'
  withShell.value = true
  showConflictsDialog.value = false
  targets.value = []
  supplements.value = {}
  androidPackage.value = ''
  identity.value = 'default'
  sdkLicense.value = false
  previousVersion.value = null
  if (project) void load()
}, { flush: 'sync' })
onDeactivated(() => infoRequest?.abort())
onBeforeUnmount(() => infoRequest?.abort())
usePageScroll(load)
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('导出游戏')" :subtitle="session.currentProject" help-section="11" />
        </template>
        <template #actions>
          <n-button v-if="info" size="small" :render-icon="renderIcon(FolderOpenOutline)" @click="revealExports">
            {{ tr('打开导出目录') }}
          </n-button>
          <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)"
                    :title="tr('刷新')" :aria-label="tr('刷新')" @click="load" />
        </template>
      </page-toolbar>
    </template>

    <n-alert v-if="failed" type="error" role="alert" class="load-error">
      {{ info ? tr('刷新失败，仍显示上次结果') : tr('加载失败') }}
      <n-button size="small" secondary @click="load">{{ tr('重试') }}</n-button>
    </n-alert>
    <div v-if="loading && !info" class="inline" role="status"><n-spin size="small" />{{ tr('加载中…') }}</div>

    <div v-if="info" class="export-view">
      <div class="export-grid">
        <div class="page-stack">
          <n-card size="small" :title="tr('导出为')">
            <div class="page-stack">
              <div class="modes" role="radiogroup" :aria-label="tr('导出为')">
                <label v-for="option in (['original', 'platform'] as const)" :key="option" class="mode">
                  <input v-model="mode" type="radio" name="export-mode" :value="option">
                  <span>
                    <strong>{{ option === 'original' ? tr('原结构 ZIP') : tr('按平台打包') }}</strong>
                    <span class="rt-t2 rt-fs13">{{ option === 'original' ? tr('成功后替换同名文件。') : tr('按批次保留各平台成品。') }}</span>
                  </span>
                </label>
              </div>
              <template v-if="mode === 'original'">
                <n-checkbox v-if="info.has_shell" v-model:checked="withShell">
                  {{ tr('带 macOS 应用壳（解压后可双击运行）') }}
                </n-checkbox>
              </template>
              <template v-else>
                <n-checkbox-group v-model:value="targets" class="platforms" :aria-label="tr('按平台打包')">
                  <n-checkbox v-for="p in platforms" :key="p.id" :value="p.id">
                    <strong>{{ p.name }}</strong>
                    <span class="rt-fs12 rt-t2">{{ p.format }}</span>
                    <span v-if="p.id === 'android'" class="rt-fs12 rt-warning">{{ tr('实验性功能') }}</span>
                  </n-checkbox>
                </n-checkbox-group>
                <div v-if="emptySelection" class="rt-warning rt-fs13" role="alert">{{ tr('请至少选择一个平台') }}</div>
                <div v-if="android" class="android">
                  <span class="rt-t2 rt-fs13">{{ tr('下载 Google 组件前需同意许可。') }}</span>
                  <div class="inline">
                    <n-checkbox v-model:checked="sdkLicense">{{ tr('我同意 Android SDK 许可协议') }}</n-checkbox>
                    <a href="https://developer.android.com/studio#terms" target="_blank" rel="noopener noreferrer" class="rt-primary">Android SDK</a>
                  </div>
                  <details>
                    <summary>Android · {{ tr('高级设置') }}</summary>
                    <n-form label-placement="top" :show-feedback="false" class="fields">
                      <n-form-item label="applicationId">
                        <n-input v-model:value="androidPackage" :input-props="{ 'aria-label': 'applicationId' }" placeholder="auto" />
                      </n-form-item>
                      <n-form-item label="Signing ID">
                        <n-input v-model:value="identity" :input-props="{ 'aria-label': 'Signing ID' }" placeholder="default / external" />
                      </n-form-item>
                      <n-form-item :label="tr('上一版 versionCode')">
                        <n-input-number v-model:value="previousVersion" class="version" :input-props="{ 'aria-label': tr('上一版 versionCode') }"
                                        :min="0" :max="2099999999" :precision="0" placeholder="0" />
                      </n-form-item>
                    </n-form>
                  </details>
                </div>
                <details v-if="selected.length">
                  <summary>{{ tr('同版本目标原包（可选）') }}</summary>
                  <n-form label-placement="top" :show-feedback="false" class="fields">
                    <n-form-item v-for="p in selected" :key="p.id" :label="packageLabel(p)">
                      <n-input v-model:value="supplements[p.id]" :input-props="{ 'aria-label': packageLabel(p) }" :placeholder="tr('路径')" />
                    </n-form-item>
                  </n-form>
                </details>
              </template>
              <div class="section">
                <div class="inline between">
                  <strong>{{ tr('语言切换方式') }}</strong>
                  <span v-if="info.target" class="rt-t2 rt-fs13">{{ tr('目标语言') }} · {{ targetLabel }}</span>
                </div>
                <n-radio-group v-model:value="languageSwitch" name="export-language-switch" :aria-label="tr('语言切换方式')">
                  <div class="inline">
                    <n-radio value="default" :disabled="!isModeEnabled('default', info)">{{ defaultSwitchLabel }}</n-radio>
                    <n-radio value="float" :disabled="!isModeEnabled('float', info)">{{ tr('浮标') }}</n-radio>
                    <n-radio value="inline" :disabled="!isModeEnabled('inline', info)">{{ tr('内嵌按钮') }}</n-radio>
                  </div>
                </n-radio-group>
                <div class="lang-switch__hints rt-t2 rt-fs13">
                  <div v-if="isModeEnabled(languageSwitch, info)">{{ languageHint }}</div>
                  <div v-for="line in languageReasons" :key="line">{{ line }}</div>
                </div>
              </div>
            </div>
          </n-card>

          <n-card size="small" :title="tr('导出前检查')">
            <div class="page-stack">
              <div v-if="info.total" class="group">
                <div class="inline between">
                  <span>{{ tr('已翻译') }} <strong>{{ info.translated }}/{{ info.total }}</strong></span>
                  <span class="rt-t2">{{ info.percent }}%</span>
                </div>
                <progress-line :value="info.percent / 100" :show-text="false" />
                <details>
                  <summary>{{ tr('翻译进度') }}</summary>
                  <div v-for="row in progressRows" :key="row.path" class="inline between">
                    <n-button text type="primary" @click="$router.push(row.path)">{{ row.name }}</n-button>
                    <span>{{ row.stats?.translated }}/{{ row.stats?.total }}</span>
                  </div>
                </details>
              </div>
              <n-empty v-else :description="tr('还没有可翻译的内容')" />
              <div v-if="untranslated" class="inline between">
                <span class="rt-warning">{{ tr('{count} 条未翻译，导出时保留原文。').replace('{count}', String(untranslated)) }}</span>
                <div class="inline">
                  <template v-for="row in progressRows" :key="row.path">
                    <n-button v-if="row.stats && row.stats.translated < row.stats.total" text type="primary"
                              @click="$router.push(row.path)">{{ row.name }} {{ row.stats.total - row.stats.translated }}</n-button>
                  </template>
                </div>
              </div>
              <quality-summary v-if="info.quality" :summary="info.quality" @changed="load" />
              <div v-if="info.player_name_warnings?.length" class="inline between">
                <span class="rt-warning">{{ tr('动态名称待确认') }} ·
                  <bdi>{{ info.player_name_warnings.map(name => '[' + name + ']').join(' ') }}</bdi>
                </span>
                <n-button text type="primary" @click="$router.push('/strings')">{{ tr('UI 字符串') }}</n-button>
              </div>
              <div v-if="info.markup_issues.count" class="rt-warning">
                {{ tr('{count} 条译文未通过安全检查，导出时保留原文。').replace('{count}', String(info.markup_issues.count)) }}
              </div>
              <override-conflicts-alert v-if="info.override_conflicts.count"
                :count="info.override_conflicts.count" :samples="info.override_conflicts.samples" @review="showConflictsDialog = true" />
              <n-alert v-if="info.legacy_no_backup" type="warning" size="small">
                {{ tr('该项目创建时未备份游戏原始脚本字节码，导出包将携带 SDK 重编的字节码；建议用原始游戏重新建项或更新项目。') }}
              </n-alert>
              <div v-if="info.target?.locale" class="section" data-testid="export-font-check">
                <div class="inline between">
                  <strong>{{ tr('目标字体与排版检查') }}</strong>
                  <n-button text type="primary" @click="$router.push('/font-config')">{{ tr('字体配置') }}</n-button>
                </div>
                <div class="rt-t2 rt-fs13">
                  {{ tr('目标：') }}{{ targetLabel }}（{{ info.target.locale }}{{ tr('）· 方向：') }}{{ fontSample.rtl ? tr('右向（RTL）') : tr('左向（LTR）') }}
                  <template v-if="fontPreview?.name"> {{ tr('· 字体：') }}<bdi>{{ fontPreview.name }}</bdi></template>
                </div>
                <font-preview
                  v-if="fontPreview?.fallback_src"
                  :src="fontPreview.src"
                  :available="false"
                  :fallback-src="fontPreview.fallback_src"
                  :target="info.target"
                />
                <n-alert v-if="fontSample.rtl" type="warning" size="small" data-testid="export-rtl-warning">
                  {{ tr('右向文字（RTL）提示：') }}{{ fontSample.riskNote }}
                </n-alert>
                <n-alert v-else-if="fontSample.riskNote" type="warning" size="small" data-testid="export-script-warning">
                  {{ fontSample.riskNote }}
                </n-alert>
                <n-alert v-if="hasFontCoverageGap" type="warning" size="small" data-testid="export-font-missing">
                  {{ tr('检测到当前字体可能缺少') }}{{ targetLabel }}{{ tr('字形') }}<template v-if="missingFontChars.length">{{ tr('（示例：') }}{{ missingFontChars.slice(0, 12).join(' ') }}）</template>{{ tr('，未覆盖前请勿视为可用字体。软件不会自动下载或引入字体。') }}
                </n-alert>
                <n-alert v-else-if="hasUnverifiedFont" type="info" size="small" data-testid="export-font-unverified">
                  {{ tr('尚未确认当前字体对') }}{{ targetLabel }}{{ tr('的字形覆盖，请勿假定字体可用。可前往「字体配置」核对或手动添加本地字体；软件不会自动下载或引入字体。') }}
                </n-alert>
              </div>
            </div>
          </n-card>
        </div>

        <n-card class="review" size="small" :title="tr('本次导出')">
          <div class="page-stack">
            <div class="group" aria-live="polite">
              <div v-if="mode === 'original'" class="inline">
                <n-icon size="24" class="rt-primary"><archive-outline /></n-icon>
                <div>
                  <strong><bdi>{{ originalName }}</bdi></strong>
                  <div v-if="info.has_shell && withShell" class="rt-t2 rt-fs13"><bdi>{{ session.currentProject }}.app</bdi></div>
                  <div v-if="info.source_platform === 'android'" class="rt-warning">ZIP ≠ APK</div>
                </div>
              </div>
              <span v-if="emptySelection" class="rt-t2">{{ tr('请至少选择一个平台') }}</span>
              <div v-for="p in selected" :key="p.id" class="inline">
                <n-icon size="24" class="rt-primary"><archive-outline /></n-icon>
                <div>
                  <strong>{{ p.name }}</strong> · <bdi class="rt-t2 rt-fs13">{{ p.format }}</bdi>
                  <div v-if="p.id === 'mac'" class="rt-warning rt-fs13">{{ tr('未签名，未公证') }}</div>
                </div>
              </div>
            </div>
            <div class="section rt-fs13">
              <div v-if="info.target" class="inline between"><span class="rt-t2">{{ tr('目标语言') }}</span>{{ targetLabel }}</div>
              <div class="inline between">
                <span class="rt-t2">{{ tr('语言切换方式') }}</span>
                <span>{{ languageSummary }}</span>
              </div>
              <div v-if="untranslated" class="inline between rt-warning">{{ tr('未翻译') }}<span>{{ untranslated }}</span></div>
              <div v-if="info.markup_issues.count" class="inline between rt-warning">{{ tr('译文检查') + ' · ' + tr('错误') }}<span>{{ info.markup_issues.count }}</span></div>
              <span class="rt-t2">{{ tr('目录') }}</span>
              <bdi class="rt-mono rt-path-text path">{{ info.exports_dir }}</bdi>
            </div>
            <div class="section">
              <div class="rt-t2 rt-fs13">{{ tr('自动修复可能改写译文并产生模型费用。') }}</div>
              <n-button v-if="isRunning && activeJob" block @click="showProgress">{{ tr('查看任务') }}</n-button>
              <persistent-confirm v-else-if="untranslated && canExport" :key="outputNames + languageSwitch + withShell"
                                  :positive-text="tr('开始导出')" :negative-text="tr('取消')" @positive-click="startExport">
                <template #trigger>
                  <n-button block type="primary" :render-icon="renderIcon(PlayOutline)">{{ actionLabel }}</n-button>
                </template>
                <div class="confirm-copy">
                  <strong><bdi>{{ outputNames }}</bdi></strong>
                  <div>{{ tr('还有') }} {{ untranslated }} {{ tr('条未翻译，导出包中这些内容将保持原文。确定导出？') }}</div>
                </div>
              </persistent-confirm>
              <n-button v-else block type="primary" :loading="loading || isRunning" :disabled="!canExport"
                        :render-icon="renderIcon(PlayOutline)" @click="startExport">{{ actionLabel }}</n-button>
            </div>
          </div>
        </n-card>
      </div>
    </div>
    <override-conflicts-dialog v-model:show="showConflictsDialog" :project="session.currentProject || ''"
      :has-translator="session.hasTranslator" @changed="load" />
  </page-shell>
</template>

<style scoped>
.export-view { container-type: inline-size; overflow-wrap: anywhere; }
.export-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr);
  align-items: start;
  gap: var(--rt-space-4);
}
.section, .group, .android, .fields {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-2);
  min-inline-size: 0;
}
.version { inline-size: 100%; }
.section { border-block-start: 1px solid var(--rt-border); padding-block-start: var(--rt-space-4); }
.inline, .platforms {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--rt-space-2) var(--rt-space-3);
}
.between { justify-content: space-between; }
.inline > *, .review { min-inline-size: 0; }
.modes { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 190px), 1fr)); gap: var(--rt-space-3); }
.mode {
  display: flex;
  align-items: baseline;
  gap: var(--rt-space-2);
  padding: var(--rt-space-3);
  border-radius: var(--rt-radius-md);
  border: 1px solid var(--rt-borderStrong);
  cursor: pointer;
}
.mode input { margin: 0; accent-color: var(--rt-primary); }
.mode:hover, .mode:has(:checked) { border-color: var(--rt-primary); }
.mode:has(:checked) { background: var(--rt-surfaceActive); }
.mode:has(:checked) strong { color: var(--rt-primary); }
.mode strong, .platforms span { display: block; }
.platforms { align-items: flex-start; justify-content: space-between; }
.android { padding: var(--rt-space-3); background: var(--rt-surface0); border-radius: var(--rt-radius-md); }
summary { color: var(--rt-primary); cursor: pointer; font-size: var(--rt-fs-sm); }
details[open] > summary { margin-block-end: var(--rt-space-2); }
.path { user-select: text; }
.load-error { margin-block-end: var(--rt-space-3); }
.confirm-copy { max-inline-size: min(70vw, 360px); overflow-wrap: anywhere; }
@media (min-height: 800px) {
  .review { position: sticky; inset-block-start: 0; }
}
@container (max-width: 740px) {
  .export-grid { grid-template-columns: minmax(0, 1fr); }
  .review { position: static; }
}
</style>
