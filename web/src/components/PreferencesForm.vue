<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, onUnmounted, ref, watch } from 'vue'
import { NButton, NCard, NInput, NInputGroup, NInputNumber, NModal, NSelect, NSpace, NSwitch, NText, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import { isGui, pickDirectory } from '../api/native'
import { modes, switches, type Defaults, type Setup } from '../composables/preferences'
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
const values = ref<Defaults>({ ...props.setup.values, flags: { ...props.setup.values.flags } })
function syncAutoCheck(e: Event) {
  values.value.auto_check = (e as CustomEvent<boolean>).detail
}
onMounted(() => window.addEventListener('rt:auto-check', syncAutoCheck))
onUnmounted(() => window.removeEventListener('rt:auto-check', syncAutoCheck))
const mode = ref<ThemeMode>(theme.mode)
watch(() => theme.mode, v => { mode.value = v })
const home = ref(props.setup.home)
const busy = ref(false)
const custom = computed(() => values.value.preset === 'custom')
const styleEnabled = computed(() => {
  const p = values.value
  return (p.preset === 'custom' ? p.flags : props.setup.presets[p.preset]).style_guide
})
const themes = [{label:'跟随系统', value:'system'}, {label:'浅色', value:'light'}, {label:'深色', value:'dark'}]
const migrating = computed(() => home.value.trim() !== props.setup.home)
const model = ref<{openCreate: () => void}>()
const confirmMove = ref(false)
function show(i: number) { return !wizard.value || i === step.value }
async function browse(data: boolean) {
  const path = await pickDirectory()
  if (path) {
    if (data) home.value = path
    else values.value.directory = path
  }
}
function skip() {
  const p = props.setup.values
  if (step.value === 0) Object.assign(values.value, {
    preset:p.preset, flags:{...p.flags}, keep_names:p.keep_names, style:p.style,
  })
  if (step.value === 1) {
    Object.assign(values.value, {backup:p.backup, directory:p.directory, history:p.history})
    home.value = props.setup.home
  }
  if (step.value === 2) {
    mode.value = theme.mode
    values.value.auto_check = p.auto_check
  }
  step.value++
}
async function keep() {
  busy.value = true
  try {
    await api.post('/api/preferences/keep')
    emit('done', props.setup.values.auto_check)
  } catch (e) { toastError(message,e) }
  finally { busy.value = false }
}
async function save(move = false) {
  if (migrating.value && !move) { confirmMove.value = true; return }
  busy.value = true
  confirmMove.value = false
  try {
    if (values.value.history == null || !home.value.trim()) {
      message.warning('请填写数据目录和历史版本保留数量')
      return
    }
    await api.put('/api/preferences', values.value)
    theme.setMode(mode.value)
    if (migrating.value) {
      try {
        await api.put('/api/settings/data-dir', {path:home.value.trim()})
      } catch (e) {
        message.warning('偏好已保存，数据迁移未完成。请检查路径配置。')
        toastError(message,e)
      }
    }
    wizard.value = false
    message.success('已保存偏好')
    emit('done', values.value.auto_check)
  } catch (e) { toastError(message,e) }
  finally { busy.value = false }
}
</script>

<template>
  <!-- 保持同一个弹窗根节点，避免欢迎页与向导同时参与 Modal 的进出场布局。 -->
  <n-card :title="welcome ? '欢迎回来' : wizard ? '初始设置 · ' + steps[step] : '新项目默认值'">
    <template v-if="!welcome" #header-extra>
      <n-text v-if="wizard" depth="3">{{ step + 1 }} / {{ steps.length }}</n-text>
      <n-button v-else size="small" @click="step = 0; wizard = true">重新运行向导</n-button>
    </template>
    <template v-if="welcome">
      <p>检测到已有数据。可以保留现有设置，也可以为今后新建的项目设置默认值。已有项目和模型配置会保留。</p>
      <n-text depth="3">以后可从「设置 → 偏好设置」重新进入向导。</n-text>
    </template>
    <template v-else>
      <div v-if="wizard" class="step-line" aria-hidden="true">
        <i v-for="(_,i) in steps" :key="i" :class="{active:i<=step}" />
      </div>
      <div class="preferences" :class="{ 'modal-scroll': initial }">
        <section v-if="show(0)">
          <n-text depth="3">仅用于新建项目，现有项目保留各自的翻译设置。</n-text>
          <label>翻译模式<n-select v-model:value="values.preset" :options="modes" /></label>
          <n-text depth="3">{{ ({deep:'质量优先，启用全部辅助功能。',light:'注入人名表、术语表和角色翻译建议。',bulk:'只处理当前批次，不注入额外参考。',custom:'按需组合翻译辅助功能。'})[values.preset] }}</n-text>
          <template v-if="custom">
            <label v-for="[key, title] in switches" :key="key">{{ title }}<n-switch v-model:value="values.flags[key]" /></label>
            <label>人物特征<n-select v-model:value="values.flags.character_profile" :options="[{label:'全量',value:'full'},{label:'仅翻译建议',value:'advice_only'},{label:'关闭',value:'off'}]" /></label>
          </template>
          <label>人名处理<n-select :value="Number(values.keep_names)" @update:value="v => values.keep_names = !!v" :options="[{label:'翻译人名',value:0},{label:'保留原名',value:1}]" /></label>
          <n-text depth="3">保留原名会将未翻译角色标记为保留，仍可在人名页逐个调整。</n-text>
          <span>翻译风格指南</span>
          <n-input v-model:value="values.style" type="textarea" :maxlength="5000" :rows="3" placeholder="可选，例如「保留原作的幽默感，对话自然口语化」" />
          <n-text v-if="!styleEnabled" depth="3">当前模式不注入风格指南，内容仍会存入项目。</n-text>
        </section>
        <section v-if="show(1)">
          <strong>存储与备份</strong>
          <span>数据目录</span>
          <n-input-group><n-input v-model:value="home" /><n-button v-if="isGui()" @click="browse(true)">浏览</n-button></n-input-group>
          <n-text v-if="migrating" type="warning">保存时需要迁移已有数据，可能重启服务。</n-text>
          <label>备份原游戏<n-switch v-model:value="values.backup" /></label>
          <n-text depth="3">创建或更新时保存完整原游戏，约占一份游戏的空间。每次可单独选择。关闭后仍可手动补备份。</n-text>
          <span>备份位置</span>
          <n-input-group><n-input v-model:value="values.directory" clearable :placeholder="setup.default_dir" /><n-button v-if="isGui()" @click="browse(false)">浏览</n-button></n-input-group>
          <n-text depth="3">留空随数据目录迁移。指定外部目录后存入其 rt-originals 子目录，已存备份保持原位。</n-text>
          <label>每个项目保留的历史版本数<n-input-number v-model:value="values.history" :min="0" :max="100" :precision="0" :clearable="false" /></label>
          <n-text depth="3">超出数量的旧版本在「游戏备份」中标为可清理，删除前会请你确认。</n-text>
        </section>
        <section v-if="show(2)">
          <strong>软件偏好</strong>
          <label>启动时自动检查更新<n-switch v-model:value="values.auto_check" /></label>
          <label>界面主题<n-select v-model:value="mode" :options="themes" /></label>
        </section>
        <section v-if="wizard && step === 3">
          <n-text>{{ session.hasTranslator ? '已有可用的模型配置，可以直接继续。' : '添加服务商、密钥和模型，测试连接后保存。也可以稍后在「模型配置」中设置。' }}</n-text>
          <n-text depth="3">模型配置单独保存，立即生效。</n-text>
          <model-settings ref="model" embedded @saved="session.refresh()" />
          <n-button :disabled="!model" @click="model?.openCreate()">添加模型配置</n-button>
        </section>
        <section v-if="wizard && step === 4">
          <label>翻译模式<strong>{{ modes.find(m => m.value === values.preset)?.label }}</strong></label>
          <label>人名处理<span>{{ values.keep_names ? '保留原名' : '翻译人名' }}</span></label>
          <label>备份原游戏<span>{{ values.backup ? '开启' : '关闭' }}</span></label>
          <label>自动检查更新<span>{{ values.auto_check ? '开启' : '关闭' }}</span></label>
          <label>主题<span>{{ themes.find(t => t.value === mode)?.label }}</span></label>
          <label>模型配置<span>{{ session.hasTranslator ? '已配置' : '稍后配置' }}</span></label>
        </section>
      </div>
    </template>
    <template #footer>
      <n-space v-if="welcome" justify="end">
        <n-button :loading="busy" @click="keep">保留原配置</n-button>
        <n-button type="primary" :disabled="busy" @click="welcome = false">进入设置向导</n-button>
      </n-space>
      <n-space v-else justify="space-between" align="center">
        <n-button v-if="initial" quaternary :disabled="busy" @click="keep">{{ setup.existing ? '保留原配置' : '跳过，使用默认值' }}</n-button>
        <n-button v-else-if="wizard" quaternary @click="wizard = false">返回偏好设置</n-button>
        <span v-else />
        <n-space>
          <n-button v-if="wizard && step" :disabled="busy" @click="step--">上一步</n-button>
          <template v-if="wizard && step < 4">
            <n-button @click="skip">跳过此步</n-button>
            <n-button type="primary" @click="step++">下一步</n-button>
          </template>
          <n-button v-else type="primary" :loading="busy" @click="save()">{{ wizard ? '完成设置' : '保存偏好' }}</n-button>
        </n-space>
      </n-space>
    </template>
    <n-modal :mask-closable="false" v-model:show="confirmMove" preset="dialog" title="迁移数据目录？" positive-text="保存并迁移" negative-text="返回" @positive-click="save(true)">
      将项目、设置和默认备份等迁移到 {{ home }}，期间请勿关闭软件。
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
label .n-select, label .n-input-number { width:46% }
</style>
