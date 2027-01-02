<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
import { computed, defineAsyncComponent, onDeactivated, onMounted, ref, watch } from 'vue'
import { NButton, NCard, NInput, NInputGroup, NInputNumber, NModal, NSelect, NSpace, NSwitch, NText, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import { isGui, pickDirectory } from '../api/native'
import { modes, switches, type Setup } from '../composables/preferences'
import { useTranslationTargets } from '../composables/useTranslationTargets'
import { usePreferenceAutosave } from '../composables/usePreferenceAutosave'
import { useThemeStore, type ThemeMode } from '../theme/theme'
import { useSessionStore } from '../stores/session'

const ModelSettings = defineAsyncComponent(() => import('../pages/SettingsPage.vue'))
const props = defineProps<{ setup: Setup; initial?: boolean }>()
const emit = defineEmits<{ done: [enabled: boolean] }>()
const theme = useThemeStore()
const session = useSessionStore()
const message = useMessage()
const wizard = ref(!!props.initial)
const welcome = ref(!!props.initial && props.setup.existing)
const steps = ['翻译偏好', '存储与备份', '软件偏好', '模型配置', '确认设置']
const step = ref(0)
const { values, baseline, saving, status, failed: saveFailed, invalid, flush, reset } =
  usePreferenceAutosave(props.setup, wizard, enabled => emit('done', enabled), e => toastError(message, e))
const { targets, options, loading, failed, load } = useTranslationTargets()
const uiOptions = computed(() => [{ get label() { return tr('跟随系统') }, value: 'system' }, ...options.value])
const targetOptions = computed(() => [{ get label() { return tr('跟随软件语言') }, value: 'ui' }, ...options.value])
function languageName(code: string) {
  return targets.value.find(t => t.locale === code)?.native ?? code
}
onMounted(load)
const mode = ref<ThemeMode>(theme.mode)
watch(() => theme.mode, v => { mode.value = v })
function selectMode(value: ThemeMode) {
  mode.value = value
  if (!wizard.value) theme.setMode(value)
}
const currentHome = ref(props.setup.home)
const home = ref(props.setup.home)
const busy = ref(false)
const custom = computed(() => values.value.preset === 'custom')
const styleEnabled = computed(() => {
  const p = values.value
  return (p.preset === 'custom' ? p.flags : props.setup.presets[p.preset]).style_guide
})
const themes = [{get label() { return tr('跟随系统') }, value:'system'}, {get label() { return tr('浅色') }, value:'light'}, {get label() { return tr('深色') }, value:'dark'}]
const migrating = computed(() => home.value.trim() !== currentHome.value)
const model = ref<{openCreate: () => void}>()
const confirmMove = ref(false)
onDeactivated(() => { confirmMove.value = false })
let previousHome = ''
async function startWizard() {
  if (busy.value || wizard.value || saving.value || saveFailed.value) return
  busy.value = true
  try {
    if (!await flush()) return
    previousHome = home.value
    step.value = 0
    wizard.value = true
  } finally { busy.value = false }
}
function cancelWizard() {
  reset()
  home.value = previousHome
  mode.value = theme.mode
  wizard.value = false
}
defineExpose({ startWizard, wizard, saving, status, saveFailed, busy, invalid })
function show(i: number) { return !wizard.value || i === step.value }
async function browse(data: boolean) {
  const path = await pickDirectory()
  if (path) {
    if (data) home.value = path
    else values.value.directory = path
  }
}
function skip() {
  const p = baseline.value
  if (step.value === 0) Object.assign(values.value, {
    preset:p.preset, flags:{...p.flags}, keep_names:p.keep_names, style:p.style,
  })
  if (step.value === 1) {
    Object.assign(values.value, {backup:p.backup, directory:p.directory, history:p.history})
    home.value = currentHome.value
  }
  if (step.value === 2) {
    mode.value = theme.mode
    values.value.auto_check = p.auto_check
    values.value.ui_locale = p.ui_locale ?? 'system'
    values.value.default_target = p.default_target ?? 'ui'
  }
  step.value++
}
async function keep() {
  if (busy.value) return
  busy.value = true
  try {
    await api.post('/api/preferences/keep')
    emit('done', baseline.value.auto_check)
  } catch (e) { toastError(message,e) }
  finally { busy.value = false }
}
async function save(move = false) {
  if (busy.value) return
  const path = home.value.trim()
  if (invalid.value || !path) {
    message.warning(tr('请填写数据目录和历史版本保留数量'))
    return
  }
  if (migrating.value && !move) { confirmMove.value = true; return }
  busy.value = true
  confirmMove.value = false
  try {
    if (!await flush(wizard.value)) return
    if (wizard.value) theme.setMode(mode.value)
    if (move && path !== currentHome.value) {
      try {
        const result = await api.put<{ home: string }>('/api/settings/data-dir', { path })
        home.value = currentHome.value = result.home
      } catch (e) {
        message.warning(tr('偏好已保存，数据迁移未完成。请检查路径配置。'))
        toastError(message,e)
        return
      }
    }
    if (wizard.value) {
      wizard.value = false
      message.success(tr('已保存偏好'))
      emit('done', values.value.auto_check)
    }
  } catch (e) { toastError(message,e) }
  finally { busy.value = false }
}
</script>

<template>
  <!-- 保持同一个弹窗根节点，避免欢迎页与向导同时参与 Modal 的进出场布局。 -->
  <n-card :title="welcome ? tr('欢迎回来') : wizard ? tr('初始设置 · ') + tr(steps[step]) : undefined">
    <template v-if="wizard && !welcome" #header-extra>
      <n-text depth="3">{{ step + 1 }} / {{ steps.length }}</n-text>
    </template>
    <template v-if="welcome">
      <p>{{ tr('检测到已有数据。可以保留现有设置，也可以为今后新建的项目设置默认值。已有项目和模型配置会保留。') }}</p>
      <n-text depth="3">{{ tr('以后可从「设置 → 偏好设置」重新进入向导。') }}</n-text>
    </template>
    <template v-else>
      <div v-if="wizard" class="step-line" aria-hidden="true">
        <i v-for="(_,i) in steps" :key="i" :class="{active:i<=step}" />
      </div>
      <div class="preferences" :class="{ 'modal-scroll': initial }" :inert="busy">
        <n-space v-if="saveFailed && !wizard" align="center" role="alert">
          <n-text type="error">{{ tr('偏好保存失败') }}</n-text>
          <n-button size="small" @click="flush()">{{ tr('重试保存') }}</n-button>
        </n-space>
        <section v-if="show(2)">
          <strong>{{ tr('软件偏好') }}</strong>
          <label>{{ tr('软件语言') }}
            <n-select v-model:value="values.ui_locale" filterable :aria-label="tr('软件语言')"
                      :options="uiOptions" :loading="loading" :disabled="busy || loading || failed" />
          </label>
          <n-text depth="3">{{ tr('当前语言为') }} {{ languageName(uiLocale) }}{{ tr('，保存后生效。') }}</n-text>
          <label>{{ tr('默认翻译目标') }}
            <n-select v-model:value="values.default_target" filterable :aria-label="tr('默认翻译目标')"
                      :options="targetOptions" :loading="loading" :disabled="busy || loading || failed" />
          </label>
          <n-text depth="3">{{ tr('新建项目时可单独选择目标语言，已有项目的目标语言保持不变。') }}</n-text>
          <n-text v-if="failed" type="warning">
            {{ tr('无法加载语言列表，已保留原设置。') }}<n-button text type="primary" @click="load">{{ tr('重试') }}</n-button>
          </n-text>
          <label>{{ tr('启动时自动检查更新') }}<n-switch v-model:value="values.auto_check" /></label>
          <label>{{ tr('界面主题') }}<n-select :value="mode" :options="themes" @update:value="selectMode" /></label>
        </section>
        <section v-if="!wizard && $slots.about">
          <slot name="about" />
        </section>
        <section v-if="show(0)">
          <strong v-if="!wizard">{{ tr('新项目默认值') }}</strong>
          <n-text depth="3">{{ tr('仅用于新建项目，现有项目保留各自的翻译设置。') }}</n-text>
          <label>{{ tr('翻译模式') }}<n-select v-model:value="values.preset" :options="modes" /></label>
          <n-text depth="3">{{ ({deep:tr('质量优先，启用全部辅助功能。'),light:tr('人名表 + 术语表 + 内置 UI 字符串参考 + 翻译建议'),bulk:tr('只处理当前批次，不注入额外参考。'),custom:tr('按需组合翻译辅助功能。')})[values.preset] }}</n-text>
          <template v-if="custom">
            <label v-for="[key, title] in switches" :key="key"
                   :title="key === 'glossary' ? tr('术语表') + ' + ' + tr('内置 UI 字符串参考') : undefined">{{ tr(title) }}<n-switch v-model:value="values.flags[key]" /></label>
            <label>{{ tr('人物特征') }}<n-select v-model:value="values.flags.character_profile" :options="[{label:tr('全量'),value:'full'},{label:tr('仅翻译建议'),value:'advice_only'},{label:tr('关闭'),value:'off'}]" /></label>
          </template>
          <label>{{ tr('人名处理') }}<n-select :value="Number(values.keep_names)" @update:value="v => values.keep_names = !!v" :options="[{label:tr('翻译人名'),value:0},{label:tr('保留原名'),value:1}]" /></label>
          <n-text depth="3">{{ tr('保留原名会将未翻译角色标记为保留，仍可在人名页逐个调整。') }}</n-text>
          <span>{{ tr('翻译风格指南') }}</span>
          <n-input v-model:value="values.style" type="textarea" :maxlength="5000" :rows="3" :placeholder="tr('可选，例如「保留原作的幽默感，对话自然口语化」')" />
          <n-text v-if="!styleEnabled" depth="3">{{ tr('当前模式不注入风格指南，内容仍会存入项目。') }}</n-text>
        </section>
        <section v-if="show(1)">
          <strong>{{ tr('存储与备份') }}</strong>
          <span>{{ tr('数据目录') }}</span>
          <n-input-group><n-input v-model:value="home" /><n-button v-if="isGui()" @click="browse(true)">{{ tr('浏览') }}</n-button></n-input-group>
          <n-space v-if="migrating" align="center">
            <n-text type="warning">{{ tr('更改数据目录需确认迁移，可能重启服务。') }}</n-text>
            <n-button v-if="!wizard" size="small" :loading="busy" @click="save()">{{ tr('迁移数据目录') }}</n-button>
          </n-space>
          <label>{{ tr('备份原游戏') }}<n-switch v-model:value="values.backup" /></label>
          <n-text depth="3">{{ tr('创建或更新时保存完整原游戏，约占一份游戏的空间。每次可单独选择。关闭后仍可手动补备份。') }}</n-text>
          <span>{{ tr('备份位置') }}</span>
          <n-input-group><n-input v-model:value="values.directory" clearable :placeholder="setup.default_dir" /><n-button v-if="isGui()" @click="browse(false)">{{ tr('浏览') }}</n-button></n-input-group>
          <n-text depth="3">{{ tr('留空随数据目录迁移。指定外部目录后存入其 rt-originals 子目录，已存备份保持原位。') }}</n-text>
          <label>{{ tr('每个项目保留的历史版本数') }}<n-input-number v-model:value="values.history" :min="0" :max="100" :precision="0" :clearable="false" /></label>
          <n-text v-if="invalid" type="error">{{ tr('请填写数据目录和历史版本保留数量') }}</n-text>
          <n-text depth="3">{{ tr('超出数量的旧版本在「游戏备份」中标为可清理，删除前会请你确认。') }}</n-text>
        </section>
        <section v-if="wizard && step === 3">
          <n-text>{{ session.hasTranslator ? tr('已有可用的模型配置，可以直接继续。') : tr('添加服务商、密钥和模型，测试连接后保存。也可以稍后在「模型配置」中设置。') }}</n-text>
          <n-text depth="3">{{ tr('模型配置单独保存，立即生效。') }}</n-text>
          <model-settings ref="model" embedded @saved="session.refresh()" />
          <n-button :disabled="!model" @click="model?.openCreate()">{{ tr('添加模型配置') }}</n-button>
        </section>
        <section v-if="wizard && step === 4">
          <label>{{ tr('软件语言') }}<span>{{ values.ui_locale === 'system' ? tr('跟随系统') : languageName(values.ui_locale) }}</span></label>
          <label>{{ tr('默认翻译目标') }}<span>{{ values.default_target === 'ui' ? tr('跟随软件语言') : languageName(values.default_target) }}</span></label>
          <label>{{ tr('翻译模式') }}<strong>{{ modes.find(m => m.value === values.preset)?.label }}</strong></label>
          <label>{{ tr('人名处理') }}<span>{{ values.keep_names ? tr('保留原名') : tr('翻译人名') }}</span></label>
          <label>{{ tr('备份原游戏') }}<span>{{ values.backup ? tr('开启') : tr('关闭') }}</span></label>
          <label>{{ tr('自动检查更新') }}<span>{{ values.auto_check ? tr('开启') : tr('关闭') }}</span></label>
          <label>{{ tr('主题') }}<span>{{ themes.find(t => t.value === mode)?.label }}</span></label>
          <label>{{ tr('模型配置') }}<span>{{ session.hasTranslator ? tr('已配置') : tr('稍后配置') }}</span></label>
        </section>
      </div>
    </template>
    <template v-if="wizard" #footer>
      <n-space v-if="welcome" justify="end">
        <n-button :loading="busy" @click="keep">{{ tr('保留原配置') }}</n-button>
        <n-button type="primary" :disabled="busy" @click="welcome = false">{{ tr('进入设置向导') }}</n-button>
      </n-space>
      <n-space v-else justify="space-between" align="center">
        <n-button v-if="initial" quaternary :disabled="busy" @click="keep">{{ setup.existing ? tr('保留原配置') : tr('跳过，使用默认值') }}</n-button>
        <n-button v-else quaternary :disabled="busy" @click="cancelWizard">{{ tr('返回偏好设置') }}</n-button>
        <n-space>
          <n-button v-if="wizard && step" :disabled="busy" @click="step--">{{ tr('上一步') }}</n-button>
          <template v-if="wizard && step < 4">
            <n-button @click="skip">{{ tr('跳过此步') }}</n-button>
            <n-button type="primary" @click="step++">{{ tr('下一步') }}</n-button>
          </template>
          <n-button v-else type="primary" :loading="busy" @click="save()">{{ tr('完成设置') }}</n-button>
        </n-space>
      </n-space>
    </template>
    <n-modal :mask-closable="false" v-model:show="confirmMove" preset="dialog" :title="tr('迁移数据目录？')" :positive-text="tr('保存并迁移')" :negative-text="tr('返回')" @positive-click="save(true)">
      {{ tr('将项目、设置和默认备份等迁移到') }} {{ home }}{{ tr('，期间请勿关闭软件。') }}
    </n-modal>
  </n-card>
</template>
<style scoped>
.step-line { display:flex; gap:6px; margin-bottom:20px }
.step-line i { height:4px; flex:1; background:var(--rt-surface3); border-radius:4px }
.step-line i.active { background:var(--rt-primary) }
.preferences { display:grid; gap:24px; overflow-wrap:anywhere }
section { display:grid; gap:12px; min-width:0 }
section + section { border-top:1px solid var(--rt-border); padding-top:18px }
label { display:flex; align-items:center; justify-content:space-between; gap:12px }
label .n-select, label .n-input-number { inline-size: 46%; min-inline-size: 0 }
@media (max-width: 760px) {
  label { flex-wrap: wrap; gap: var(--rt-space-2); }
  label .n-select, label .n-input-number { inline-size: 100%; }
}
</style>
