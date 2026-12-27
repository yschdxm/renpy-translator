<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 导出游戏页：统计 + 一键导出（任务进度走全局对话框） */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NAlert, NButton, NCard, NCheckbox, NCheckboxGroup, NInput, NInputNumber, NRadioButton, NRadioGroup, NSpace, NText, useMessage } from 'naive-ui'
import { FolderOpenOutline, PlayOutline, RefreshOutline } from '@vicons/ionicons5'
import { api, toastError } from '../api/client'
import { renderIcon } from '../components/icons'
import MarkupIssuesDialog from '../components/MarkupIssuesDialog.vue'
import OverrideConflictsAlert, { type OverrideConflict } from '../components/OverrideConflictsAlert.vue'
import OverrideConflictsDialog from '../components/OverrideConflictsDialog.vue'
import FontPreview from '../components/FontPreview.vue'
import ProgressLine from '../components/ProgressLine.vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import ContextHint from '../components/ContextHint.vue'
import { fontSampleFor } from '../composables/useFontFace'
import { useJobsStore } from '../stores/jobs'
import { useSessionStore } from '../stores/session'
import { usePageScroll } from '../composables/usePageScroll'
import {
  defaultModeLabel, disabledReasons, isModeEnabled, modeHint, resolveMode,
  type LanguageSwitchMode, type TranslationTarget,
} from '../lib/languageSwitch'

const message = useMessage()
const jobsStore = useJobsStore()
const session = useSessionStore()

interface MarkupIssue {
  kind: string
  original: string
  translation: string
  reason: string
}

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
  markup_issues: { count: number; samples: MarkupIssue[] }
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
const showMarkupDialog = ref(false)
const showConflictsDialog = ref(false)
/** macOS 项目导出带 .app 壳（默认带；无壳项目此值无意义） */
const withShell = ref(true)
const targets = ref<string[]>([])
const supplements = ref<Record<string, string>>({})
const androidPackage = ref('')
const identity = ref('default')
const sdkLicense = ref(false)
const previousVersion = ref<number | null>(null)
const sending = ref(false)
/** 语言切换方式：default 只默认目标语言 / float 浮标 / inline 内嵌按钮 */
const languageSwitch = ref<LanguageSwitchMode>('default')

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

let infoRequest: AbortController | undefined

async function load() {
  infoRequest?.abort()
  const request = new AbortController()
  infoRequest = request
  const project = session.currentProject
  try {
    const result = await api.get<ExportInfo>('/api/current/export/info', request.signal)
    if (request.signal.aborted || project !== session.currentProject) return
    if (!info.value && result.source_platform === 'android') targets.value = ['android']
    info.value = result
    // 当前选择在这个游戏里不可用（切换项目、刷新后）：退到可用项
    languageSwitch.value = resolveMode(languageSwitch.value, info.value)
  } catch (e) {
    if (request.signal.aborted || project !== session.currentProject) return
    if (info.value) info.value = { ...info.value, font_preview: null }
    toastError(message, e)
  }
}

async function startExport() {
  if (sending.value) return
  sending.value = true
  try {
    const originals = Object.fromEntries(targets.value.filter(t => supplements.value[t]?.trim())
      .map(t => [t, supplements.value[t].trim()]))
    const data = await jobsStore.prepare(() => api.post<{ job_id: string }>('/api/current/export/game',
      { shell: withShell.value, language_switch: languageSwitch.value,
        ...(Object.keys(originals).length ? { supplements: originals } : {}),
        ...(targets.value.length ? { targets: [...targets.value] } : {}),
        ...(targets.value.includes('android')
          ? { android: { package: androidPackage.value.trim(), identity: identity.value.trim(), license: sdkLicense.value,
            previous_version: previousVersion.value || 0 } } : {}),
      }))
    jobsStore.track(data.job_id)
  } catch (e) {
    toastError(message, e)
  } finally {
    sending.value = false
  }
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
  infoRequest?.abort()
  info.value = null
  targets.value = []
  supplements.value = {}
  androidPackage.value = ''
  identity.value = 'default'
  sdkLicense.value = false
  previousVersion.value = null
  if (project) void load()
}, { flush: 'post' })
onBeforeUnmount(() => infoRequest?.abort())
usePageScroll(load)
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('导出游戏')" help-section="11" />
        </template>
        <template #actions>
          <PersistentConfirm v-if="untranslated > 0" @positive-click="startExport">
            <template #trigger>
              <n-button size="small" type="primary" :render-icon="renderIcon(PlayOutline)">{{ tr('开始导出') }}</n-button>
            </template>
            {{ tr('还有') }} {{ untranslated }} {{ tr('条未翻译，导出包中这些内容将保持原文。确定导出？') }}
          </PersistentConfirm>
          <n-button
            v-else size="small" type="primary"
            :render-icon="renderIcon(PlayOutline)" @click="startExport"
          >{{ tr('开始导出') }}</n-button>
          <n-button v-if="info" size="small" :render-icon="renderIcon(FolderOpenOutline)" @click="revealExports">
            {{ tr('打开导出目录') }}
          </n-button>
          <n-checkbox v-if="info?.has_shell && !targets.length" v-model:checked="withShell">
            {{ tr('带 macOS 应用壳（解压后可双击运行）') }}
          </n-checkbox>
          <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)" :title="tr('刷新')" :aria-label="tr('刷新')" @click="load" />
        </template>
      </page-toolbar>
    </template>
    <n-space v-if="info" align="center">
      <n-text>{{ tr('导出为') }}</n-text>
      <n-checkbox-group v-model:value="targets">
        <n-space>
          <n-checkbox value="pc">PC · Windows + Linux</n-checkbox>
          <n-checkbox value="mac">macOS · .app ZIP</n-checkbox>
          <n-checkbox value="android">Android · APK · {{ tr('实验性功能') }}</n-checkbox>
        </n-space>
      </n-checkbox-group>
    </n-space>
    <details v-if="targets.length">
      <summary>{{ tr('同版本目标原包（可选）') }}</summary>
      <n-space vertical>
        <n-input v-for="t in targets" :key="t" v-model:value="supplements[t]"
                 :placeholder="t + (t === 'android' ? ' · APK / XAPK / APKS' : ' · ZIP')" />
      </n-space>
    </details>
    <n-space v-if="targets.includes('android')" vertical>
      <n-space align="center">
        <n-checkbox v-model:checked="sdkLicense">{{ tr('我同意 Android SDK 许可协议') }}</n-checkbox>
        <a href="https://developer.android.com/studio#terms" target="_blank" rel="noopener noreferrer">Android SDK</a>
      </n-space>
      <n-input v-model:value="androidPackage" placeholder="Android applicationId · auto" />
      <n-input v-model:value="identity" placeholder="Android signing ID · default / external" />
      <n-input-number v-model:value="previousVersion" :min="0" :max="2099999999"
                      :precision="0" placeholder="Android versionCode + 1" />
    </n-space>
    <n-text v-if="!targets.length" depth="3" class="rt-fs12">
      {{ tr('导出为') }} {{ session.currentProject }}{{ tr('-translated.zip（与项目包同目录），解压即可运行') }}
      <template v-if="info?.target"> {{ tr('· 目标语言：') }}{{ targetLabel }}（{{ info.target.locale }}）</template>
    </n-text>

    <div v-if="info" class="lang-switch">
      <n-space align="center" :size="12">
        <n-text depth="3" class="rt-fs12">{{ tr('语言切换方式') }}</n-text>
        <n-radio-group v-model:value="languageSwitch" size="small">
          <n-radio-button value="default" :disabled="!isModeEnabled('default', info)">
            {{ defaultSwitchLabel }}
          </n-radio-button>
          <n-radio-button value="float" :disabled="!isModeEnabled('float', info)">
            {{ tr('浮标') }}
          </n-radio-button>
          <n-radio-button value="inline" :disabled="!isModeEnabled('inline', info)">
            {{ tr('内嵌按钮') }}
          </n-radio-button>
        </n-radio-group>
      </n-space>
      <div class="lang-switch__hints">
        <n-text v-if="isModeEnabled(languageSwitch, info)" depth="3" class="rt-fs12">
          {{ languageHint }}
        </n-text>
        <n-text v-for="line in languageReasons" :key="line" depth="3" class="rt-fs12">
          {{ line }}
        </n-text>
      </div>
    </div>

    <context-hint
      v-if="untranslated > 0"
      storage-key="rt.hint.export.untranslated"
      :text="`${tr('还有 ')}${untranslated}${tr(' 条未翻译；导出包中这些将保留原文。可回「对话翻译」用搜索筛「未翻译」继续。')}`"
    />

    <n-card size="small" style="margin: 16px 0" v-if="info">
      <n-space vertical>
        <n-space align="center">
          <n-text strong>{{ tr('总体进度:') }} {{ info.translated }}/{{ info.total }}</n-text>
          <n-text depth="3">({{ info.percent }}%)</n-text>
        </n-space>
        <progress-line :value="info.percent / 100" />
        <n-space size="large" align="center">
          <n-space align="center" size="small">
            <n-text>{{ tr('对话翻译:') }} {{ info.dialogue.translated }}/{{ info.dialogue.total }}</n-text>
            <progress-line
              :value="info.dialogue.total ? info.dialogue.translated / info.dialogue.total : 0"
              :show-text="false" style="width: 120px"
            />
          </n-space>
          <n-space align="center" size="small">
            <n-text>{{ tr('字符串翻译:') }} {{ info.ui.translated }}/{{ info.ui.total }}</n-text>
            <progress-line
              :value="info.ui.total ? info.ui.translated / info.ui.total : 0"
              :show-text="false" style="width: 120px"
            />
          </n-space>
          <n-space align="center" size="small">
            <n-text>{{ tr('人名翻译:') }} {{ info.names.translated }}/{{ info.names.total }}</n-text>
            <progress-line
              :value="info.names.total ? info.names.translated / info.names.total : 0"
              :show-text="false" style="width: 120px"
            />
          </n-space>
        </n-space>
      </n-space>
    </n-card>

    <n-card v-if="info?.target?.locale" size="small" style="margin: 0 0 16px" :title="tr('目标字体与排版检查')" data-testid="export-font-check">
      <n-space vertical :size="8">
        <n-text depth="3" class="rt-fs12">
          {{ tr('目标：') }}{{ targetLabel }}（{{ info.target.locale }}{{ tr('）· 方向：') }}{{ fontSample.rtl ? tr('右向（RTL）') : tr('左向（LTR）') }}
          <template v-if="fontPreview?.name"> {{ tr('· 字体：') }}{{ fontPreview.name }}</template>
        </n-text>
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
      </n-space>
    </n-card>

    <n-alert
      v-if="info && info.markup_issues.count > 0"
      type="warning" size="small" style="margin: 0 0 16px"
    >
      <div style="margin-bottom: 6px">
        {{ info.markup_issues.count }} {{ tr('条译文破坏了原文的 [表达式] 插值或 {标签} 标记，导出时这些条目将保留原文。') }}
        <n-button size="tiny" type="warning" secondary
          style="margin-left: 8px" @click="showMarkupDialog = true">
          {{ tr('逐条修订') }}
        </n-button>
      </div>
      <div
        v-for="(s, i) in info.markup_issues.samples" :key="i"
        style="font-size: 12px; opacity: 0.85; margin-top: 4px"
      >
        · {{ s.translation }}<br>
        <span style="opacity: 0.75">{{ s.reason }}</span>
      </div>
      <div v-if="info.markup_issues.count > info.markup_issues.samples.length"
        style="font-size: 12px; opacity: 0.75; margin-top: 4px"
      >
        {{ tr('…其余') }} {{ info.markup_issues.count - info.markup_issues.samples.length }} {{ tr('条同理，点「逐条修订」查看完整清单') }}
      </div>
    </n-alert>

    <n-alert
      v-if="info && info.legacy_no_backup"
      type="warning" size="small" style="margin: 0 0 16px"
    >
      {{ tr('该项目创建时未备份游戏原始脚本字节码，导出包将携带 SDK 重编的字节码；建议用原始游戏重新建项或更新项目。') }}
    </n-alert>

    <override-conflicts-alert
      v-if="info && info.override_conflicts.count > 0"
      :count="info.override_conflicts.count"
      :samples="info.override_conflicts.samples"
      @review="showConflictsDialog = true"
    />

    <markup-issues-dialog v-model:show="showMarkupDialog" @changed="load" />
    <override-conflicts-dialog v-model:show="showConflictsDialog" @changed="load" />
  </page-shell>
</template>

<style scoped>
/* 与下方的未翻译提示等区块拉开距离，选项与说明自成一块 */
.lang-switch { margin: 8px 0 14px; }
.lang-switch__hints {
  margin-top: 6px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
</style>
