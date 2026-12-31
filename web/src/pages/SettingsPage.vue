<script setup lang="ts">
import { tr } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 模型配置页：仅 AI 模型（SDK/数据目录在路径配置，MCP 在 MCP 接入） */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert, NButton, NCard, NCollapse, NCollapseItem, NEmpty, NForm, NFormItem, NInput,
  NInputNumber, NModal, NSelect, NSpace, NSwitch, NTag, NText, useMessage,
} from 'naive-ui'
import { AddOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { openUrl } from '../api/native'
import {
  applyProviderDefaults, explicitCachePolicy, formatCacheTtl, modelOptions,
  modelSelectionError, normalizeThinkingForModel, thinkingOptions,
  type ProviderPreset,
} from '../composables/providerPresets'
import {
  TOKEN_UNIT_OPTIONS, formatTokensBrief, parseTokensInput, pickDisplayUnit,
  switchDisplayUnit, validateCapacityPair, type TokenUnit,
} from '../lib/tokenUnits'
import { renderIcon } from '../components/icons'
import UsagePrices from '../components/UsagePrices.vue'
import { readDraft } from '../lib/workspaceDraft'
import { usePageLoad } from '../composables/usePageLoad'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import { usePageScroll } from '../composables/usePageScroll'
import { usePageActivation } from '../composables/pageActivation'

const props = defineProps<{embedded?: boolean}>()
const emit = defineEmits<{saved: []}>()
defineExpose({openCreate})
const message = useMessage()
const route = useRoute()
const router = useRouter()

interface ModelConfig {
  name: string
  provider: string
  api_base: string
  api_key: string
  model: string
  temperature: number | null
  max_tokens: number | null
  max_context: number | null
  thinking: string
  explicit_cache?: boolean
  is_active?: boolean
  capacity_valid?: boolean
  capacity_error?: string
}

const configs = ref<ModelConfig[]>([])
const priceEditor = ref<InstanceType<typeof UsagePrices>>()
const priceTargets = computed(() => configs.value.map(({ name, model }) => ({ config: name, model: model.trim() })))

const emptyForm = (): ModelConfig => ({
  name: 'DeepSeek', provider: 'deepseek', api_base: 'https://api.deepseek.com',
  api_key: '', model: 'deepseek-flash', temperature: null, max_tokens: null,
  max_context: null, thinking: 'default', explicit_cache: false,
})

const formVisible = ref(false)
// 外壳缓存本页实例，缓存实例的监听仍会触发：路由触发的弹窗只在激活时响应，
// 停用时关掉表单（渲染在 body 下，不随实例 DOM 一起被摘掉）
const { isActive } = usePageActivation(() => { formVisible.value = false })
const formEditing = ref('')   // 非空 = 编辑已有配置
const editingOriginalKey = ref('')
const form = reactive<ModelConfig>(emptyForm())
const testing = ref(false)
const presets = ref<ProviderPreset[]>([])
const onlineModels = ref<string[]>([])
const modelsLoading = ref(false)
const thinkingNormalized = ref(false)
const modelVerifyHint = ref(false)

// 上下文窗口与最大输出长度的显示数值和单位（底层真实值统一以整数 Token 存在 form 中）
const contextValue = ref<number | null>(null)
const contextUnit = ref<TokenUnit>('K')
const outputValue = ref<number | null>(null)
const outputUnit = ref<TokenUnit>('K')

const currentPreset = computed(() => form.provider === 'custom'
  ? null : presets.value.find((p) => p.id === form.provider) ?? null)
const providerOptions = computed(() => [
  ...presets.value.map((p) => ({ label: p.name, value: p.id })),
  { get label() { return tr('自定义 OpenAI 兼容接口') }, value: 'custom' },
])
const currentModelOptions = computed(() => modelOptions(
  currentPreset.value, onlineModels.value, form.model))
const currentThinkingOptions = computed(() => thinkingOptions(
  currentPreset.value, form.model))
const currentCachePolicy = computed(() => explicitCachePolicy(
  currentPreset.value, form.api_base, form.model))
const temperatureManaged = computed(() => currentPreset.value?.temperature_managed === true)

function syncCapacityInputsFromForm() {
  const ctx = pickDisplayUnit(form.max_context)
  contextValue.value = ctx.value
  contextUnit.value = ctx.unit
  const out = pickDisplayUnit(form.max_tokens)
  outputValue.value = out.value
  outputUnit.value = out.unit
}

function onContextValueChange(v: number | null) {
  contextValue.value = v
  const parsed = parseTokensInput(v, contextUnit.value, '上下文窗口')
  form.max_context = parsed.tokens
}

function onContextUnitChange(nextUnit: TokenUnit) {
  // 切换单位保持真实整数 Token 数量不变
  const currentTokens = form.max_context
    ?? parseTokensInput(contextValue.value, contextUnit.value, '上下文窗口').tokens
  if (currentTokens === null) {
    contextUnit.value = nextUnit
    return
  }
  const converted = switchDisplayUnit(currentTokens, nextUnit)
  contextValue.value = converted.value
  contextUnit.value = converted.unit
  form.max_context = currentTokens
  if (converted.fellBackToTokens) {
    message.info(tr('当前数值无法在该单位下精确整除，已保留为 Tokens 显示'))
  }
}

function onOutputValueChange(v: number | null) {
  outputValue.value = v
  const parsed = parseTokensInput(v, outputUnit.value, '最大输出长度')
  form.max_tokens = parsed.tokens
}

function onOutputUnitChange(nextUnit: TokenUnit) {
  const currentTokens = form.max_tokens
    ?? parseTokensInput(outputValue.value, outputUnit.value, '最大输出长度').tokens
  if (currentTokens === null) {
    outputUnit.value = nextUnit
    return
  }
  const converted = switchDisplayUnit(currentTokens, nextUnit)
  outputValue.value = converted.value
  outputUnit.value = converted.unit
  form.max_tokens = currentTokens
  if (converted.fellBackToTokens) {
    message.info(tr('当前数值无法在该单位下精确整除，已保留为 Tokens 显示'))
  }
}

function onProviderChange(provider: string) {
  onlineModels.value = []
  thinkingNormalized.value = false
  modelVerifyHint.value = true
  form.explicit_cache = false
  if (provider === 'custom') {
    form.provider = 'custom'
    if (!formEditing.value) form.name = tr('自定义配置')
    return
  }
  const preset = presets.value.find((p) => p.id === provider)
  if (preset) applyProviderDefaults(form, preset, !!formEditing.value)
}

function onApiBaseChange() {
  form.explicit_cache = false
}

function onApiKeyChange(value: string) {
  if (formEditing.value && value !== editingOriginalKey.value) {
    form.explicit_cache = false
  }
}

function onModelChange() {
  form.thinking = 'default'
  form.explicit_cache = false
  thinkingNormalized.value = false
  modelVerifyHint.value = true
}

const writing = ref(false)
const submitting = computed(() => writing.value || testing.value)
let modelVersion = 0
let editVersion = 0
watch([formVisible, formEditing, () => form.provider, () => form.api_base, () => form.api_key], () => {
  modelVersion++
  modelsLoading.value = false
  onlineModels.value = []
}, { flush: 'sync' })
watch(formVisible, () => { editVersion++ }, { flush: 'sync' })

async function fetchModels() {
  if (modelsLoading.value || submitting.value) return
  const ticket = ++modelVersion
  modelsLoading.value = true
  try {
    const data = await api.post<{ models: string[] }>(
      '/api/configs/models', { ...form })
    if (ticket !== modelVersion) return
    onlineModels.value = data.models
    if (data.models.length) toastOk(message, `${tr('已获取 ')}${data.models.length}${tr(' 个模型')}`)
    else message.info(tr('接口返回的模型列表为空，请手动输入模型 ID'))
  } catch (e) {
    if (ticket === modelVersion) toastError(message, e)
  } finally {
    if (ticket === modelVersion) modelsLoading.value = false
  }
}

const { loading, failed, refresh } = usePageLoad(
  () => api.get<ModelConfig[]>('/api/configs'),
  list => { configs.value = list },
  e => toastError(message, e),
)

function openCreate() {
  if (submitting.value) return
  Object.assign(form, emptyForm())
  formEditing.value = ''
  editingOriginalKey.value = ''
  onlineModels.value = []
  thinkingNormalized.value = false
  modelVerifyHint.value = false
  syncCapacityInputsFromForm()
  formVisible.value = true
}

// ?new=1：从「未配置模型」提示/首启卡直达新建配置弹窗
watch(() => route.query.new, (v) => {
  if (props.embedded || !isActive.value) return
  if (v === undefined) return
  openCreate()
  void router.replace({ query: {} })
}, { immediate: true })

async function openEdit(c: ModelConfig) {
  if (submitting.value) return
  Object.assign(form, {
    name: c.name,
    provider: c.provider,
    api_base: c.api_base,
    api_key: c.api_key,
    model: c.model,
    temperature: c.temperature ?? null,
    max_tokens: c.max_tokens ?? null,
    max_context: c.max_context ?? null,
    thinking: c.thinking || 'default',
    explicit_cache: false,
  })
  formEditing.value = c.name
  editingOriginalKey.value = c.api_key
  onlineModels.value = []
  modelVerifyHint.value = false
  const previousThinking = form.thinking
  normalizeThinkingForModel(form, currentPreset.value, form.model)
  thinkingNormalized.value = form.thinking !== previousThinking
  form.explicit_cache = currentCachePolicy.value ? c.explicit_cache === true : false
  syncCapacityInputsFromForm()
  formVisible.value = true
  const ticket = ++editVersion
  const editingName = c.name
  try {
    // 列表里的是掩码，编辑时回显真实 key
    const { api_key } = await api.get<{ api_key: string }>(
      `/api/configs/${encodeURIComponent(c.name)}/key`)
    if (ticket === editVersion && formEditing.value === editingName && form.api_key === editingOriginalKey.value) {
      editingOriginalKey.value = api_key
      form.api_key = api_key
    }
  } catch (e) {
    if (ticket === editVersion) toastError(message, e)
  }
}

function validateBeforeSubmit(): boolean {
  const modelErr = modelSelectionError(form.model)
  if (modelErr) {
    message.warning(modelErr)
    return false
  }
  const ctxParsed = parseTokensInput(contextValue.value, contextUnit.value, '上下文窗口')
  if (ctxParsed.error || ctxParsed.tokens === null) {
    message.warning(ctxParsed.error || tr('请填写有效的「上下文窗口」'))
    return false
  }
  const outParsed = parseTokensInput(outputValue.value, outputUnit.value, '最大输出长度')
  if (outParsed.error || outParsed.tokens === null) {
    message.warning(outParsed.error || tr('请填写有效的「最大输出长度」'))
    return false
  }
  const pairErr = validateCapacityPair(ctxParsed.tokens, outParsed.tokens)
  if (pairErr) {
    message.warning(pairErr)
    return false
  }
  form.max_context = ctxParsed.tokens
  form.max_tokens = outParsed.tokens
  return true
}

function submitPayload() {
  return {
    name: form.name,
    provider: form.provider,
    api_base: form.api_base,
    api_key: form.api_key,
    model: form.model,
    temperature: form.temperature,
    max_context: form.max_context,
    max_tokens: form.max_tokens,
    thinking: form.thinking,
    explicit_cache: currentCachePolicy.value ? form.explicit_cache === true : false,
  }
}

async function saveForm() {
  if (submitting.value) return
  if (!validateBeforeSubmit()) return
  writing.value = true
  try {
    if (formEditing.value) {
      await api.put(`/api/configs/${encodeURIComponent(formEditing.value)}`, submitPayload())
    } else {
      await api.post('/api/configs', submitPayload())
    }
    formVisible.value = false
    emit('saved')
    toastOk(message, tr('配置已保存'))
    window.dispatchEvent(new Event('rt:model-changed'))
    await refresh()
  } catch (e) {
    toastError(message, e)
  } finally {
    writing.value = false
  }
}

async function removeConfig(c: ModelConfig) {
  if (submitting.value) return
  writing.value = true
  try {
    await api.del(`/api/configs/${encodeURIComponent(c.name)}`)
    toastOk(message, tr('配置已删除'))
    window.dispatchEvent(new Event('rt:model-changed'))
    await refresh()
  } catch (e) {
    toastError(message, e)
  } finally {
    writing.value = false
  }
}

async function activateConfig(c: ModelConfig) {
  if (submitting.value) return
  writing.value = true
  try {
    await api.post(`/api/configs/${encodeURIComponent(c.name)}/activate`)
    toastOk(message, `${tr('已激活: ')}${c.name}`)
    window.dispatchEvent(new Event('rt:model-changed'))
    await refresh()
  } catch (e) {
    toastError(message, e)
  } finally {
    writing.value = false
  }
}

async function testConnection() {
  if (submitting.value) return
  if (!validateBeforeSubmit()) return
  testing.value = true
  try {
    const result = await api.post<{ model: string; response: string }>(
      '/api/configs/test', submitPayload())
    toastOk(message, `${tr('连接成功（')}${result.model}）`)
  } catch (e) {
    toastError(message, e)
  } finally {
    testing.value = false
  }
}

onMounted(async () => {
  await Promise.all([
    refresh(),
    api.get<ProviderPreset[]>('/api/config-presets').then((data) => {
      presets.value = data
    }).catch(e => toastError(message, e)),
  ])
})
if (!props.embedded) usePageScroll(refresh)
</script>

<template>
  <page-shell v-if="!embedded">
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('模型配置')" help-section="1" />
        </template>
        <template #actions>
          <n-button size="small" type="primary" :render-icon="renderIcon(AddOutline)"
                    :disabled="submitting" @click="openCreate">{{ tr('新建配置') }}</n-button>
        </template>
        <template #refresh><page-refresh :failed="failed" :loading="loading" :disabled="submitting" @refresh="refresh" /></template>
      </page-toolbar>
    </template>

    <div class="page-narrow page-stack">
    <n-text depth="3" class="page-hint">
      {{ tr('已激活的配置对所有项目全局生效，保存后立即应用。 Ren\'Py SDK 与数据目录见「路径配置」；AI 编程助手接入见「MCP 接入」。') }}
    </n-text>

    <n-empty v-if="!loading && !failed && !configs.length" :description="tr('暂无模型配置')" style="margin-block: var(--rt-space-8)" />

    <div v-else class="settings-list">
    <n-card v-for="c in configs" :key="c.name" size="small">
      <div class="settings-card__row">
        <n-space align="center" wrap class="settings-card__info">
          <n-text strong class="rt-path-text">{{ c.name }}</n-text>
          <n-tag v-if="c.is_active" size="small" type="success">{{ tr('已激活') }}</n-tag>
          <n-tag v-if="c.capacity_valid === false" size="small" type="warning">{{ tr('需补全容量') }}</n-tag>
          <n-tag size="small" :bordered="false">{{ c.model }}</n-tag>
          <n-text depth="3" class="rt-fs12">
            {{ tr('窗口') }} {{ formatTokensBrief(c.max_context) }} {{ tr('· 输出') }} {{ formatTokensBrief(c.max_tokens) }}
          </n-text>
          <n-text depth="3" class="rt-fs12 rt-path-text">{{ c.api_base }}</n-text>
        </n-space>
        <n-space class="settings-card__actions">
          <n-button v-if="!c.is_active" size="small" type="primary" secondary
                    :disabled="submitting" @click="activateConfig(c)">{{ tr('激活') }}</n-button>
          <n-button size="small" :disabled="submitting" @click="openEdit(c)">{{ tr('编辑') }}</n-button>
          <PersistentConfirm @positive-click="removeConfig(c)">
            <template #trigger>
              <n-button size="small" :disabled="submitting" type="error" quaternary>{{ tr('删除') }}</n-button>
            </template>
            <span class="rt-path-text">{{ tr('确定删除配置「') }}{{ c.name }}」？</span>
          </PersistentConfirm>
        </n-space>
      </div>
    </n-card>
    </div>

    <n-card v-if="configs.length || priceEditor?.dirty || priceEditor?.saving || readDraft('models.prices')" :title="tr('用量计价')" size="small">
      <usage-prices ref="priceEditor" :targets="priceTargets" />
    </n-card>
    </div>
  </page-shell>
    <n-modal class="rt-modal-standard rt-form-modal" :mask-closable="false" v-model:show="formVisible" :closable="!submitting" :close-on-esc="!submitting" preset="card"
             :title="formEditing ? tr('编辑配置') : tr('新建配置')">
      <div class="modal-scroll">
      <n-form :disabled="submitting" label-placement="top" class="settings-form">
        <n-form-item :label="tr('名称')">
          <n-input v-model:value="form.name" :disabled="!!formEditing" />
        </n-form-item>
        <n-form-item :label="tr('服务商')">
          <n-select
            v-model:value="form.provider" :options="providerOptions"
            @update:value="onProviderChange"
          />
        </n-form-item>
        <n-form-item v-if="form.provider === 'custom'" label="API Base">
          <n-input v-model:value="form.api_base" @update:value="onApiBaseChange" />
        </n-form-item>
        <n-form-item label="API Key">
          <div class="settings-inline-field">
            <n-input v-model:value="form.api_key" type="password" show-password-on="click"
                     placeholder="sk-..." class="settings-flex-input" @update:value="onApiKeyChange" />
            <n-button
              v-if="currentPreset?.api_key_url" text size="tiny" type="primary"
              class="settings-key-link" @click="openUrl(currentPreset.api_key_url)"
            >{{ tr('获取 API Key') }}</n-button>
          </div>
        </n-form-item>
        <n-form-item :label="tr('模型')">
          <div class="settings-inline-field">
            <n-select
              v-model:value="form.model" :options="currentModelOptions"
              filterable tag :placeholder="tr('选择或输入模型 ID')" class="settings-flex-input"
              @update:value="onModelChange"
            />
            <n-button size="small" :loading="modelsLoading" @click="fetchModels">
              {{ tr('获取模型列表') }}
            </n-button>
          </div>
        </n-form-item>
        <n-text v-if="!form.model.trim()" depth="3" class="rt-field-hint settings-field-hint">
          {{ tr('当前服务商没有内置默认模型，请获取模型列表或手动输入模型 ID。') }}
        </n-text>
        <n-alert v-if="modelVerifyHint" type="info" :show-icon="false" class="settings-alert">
          {{ tr('已切换服务商或模型，请核对下方的上下文窗口与最大输出长度（程序不会按模型名称猜测容量）。') }}
          {{ tr('· 更换模型后请重新核对价格。') }}
        </n-alert>
        <n-form-item :label="tr('上下文窗口')" required>
          <n-space :wrap="false" class="settings-pair">
            <n-input-number
              :value="contextValue"
              :min="0"
              :show-button="false"
              :placeholder="tr('按模型服务实际容量填写')"
              style="flex: 1; min-inline-size: 0"
              @update:value="onContextValueChange"
            />
            <n-select
              :value="contextUnit"
              :options="TOKEN_UNIT_OPTIONS"
              class="settings-unit-select"
              @update:value="onContextUnitChange"
            />
          </n-space>
        </n-form-item>
        <n-text depth="3" class="rt-field-hint settings-field-hint">
          {{ tr('模型服务实际提供的总窗口容量（1 K = 1,024 Tokens，1 M = 1,048,576 Tokens）；本地模型按实际加载值填写。') }}
        </n-text>
        <n-form-item :label="tr('最大输出长度')" required>
          <n-space :wrap="false" class="settings-pair">
            <n-input-number
              :value="outputValue"
              :min="0"
              :show-button="false"
              :placeholder="tr('单次允许的最大输出')"
              style="flex: 1; min-inline-size: 0"
              @update:value="onOutputValueChange"
            />
            <n-select
              :value="outputUnit"
              :options="TOKEN_UNIT_OPTIONS"
              class="settings-unit-select"
              @update:value="onOutputUnitChange"
            />
          </n-space>
        </n-form-item>
        <n-text depth="3" class="rt-field-hint settings-field-hint">
          {{ tr('单次请求允许的最大输出 Token 数（包含服务商计入额度的思考消耗），用于生成上限与动态分批约束。') }}
        </n-text>
        <n-collapse>
          <n-collapse-item :title="tr('高级设置')" name="advanced">
            <n-form-item :label="tr('温度')">
              <n-input-number v-model:value="form.temperature" :step="0.05" clearable
                              :disabled="temperatureManaged"
                              :placeholder="tr('留空则使用模型默认值')" style="inline-size: 100%" />
            </n-form-item>
            <n-text v-if="temperatureManaged" depth="3" class="rt-field-hint settings-field-hint">
              {{ tr('当前服务商的思考模式由模型管理采样温度，此设置不会发送。') }}
            </n-text>
            <n-form-item :label="tr('思考模式')">
              <n-select v-model:value="form.thinking" :options="currentThinkingOptions" />
            </n-form-item>
            <n-text depth="3" class="rt-field-hint settings-field-hint">
              <template v-if="form.provider === 'custom'">
                {{ tr('自定义接口使用通用 thinking 参数。接口不支持时『测试连接』会报错， 改回默认值即可。') }}
              </template>
              <template v-else>
                {{ tr('仅当前模型明确支持的思考模式可选，未验证模型跟随默认行为。') }}
              </template>
              {{ tr('思考内容计入最大输出长度，所有翻译与审查功能均沿用此设置。') }}
            </n-text>
            <n-text v-if="thinkingNormalized" type="warning" class="rt-field-hint settings-field-hint">
              {{ tr('原配置的思考模式不适用于当前模型，已改为跟随默认。') }}
            </n-text>
            <template v-if="currentCachePolicy">
              <n-form-item :label="tr('显式缓存')" class="settings-cache-item">
                <n-switch v-model:value="form.explicit_cache" />
              </n-form-item>
              <n-text depth="3" class="rt-field-hint settings-field-hint">
                {{ tr('默认关闭。可复用前缀达到估算门槛后才启用，实际计量由服务商决定。 最低长度') }} {{ currentCachePolicy.min_tokens.toLocaleString() }} {{ tr('Token， 有效期') }} {{ formatCacheTtl(currentCachePolicy.ttl_seconds) }}。
                {{ currentCachePolicy.pricing }}
              </n-text>
            </template>
          </n-collapse-item>
        </n-collapse>
      </n-form>
      </div>
      <template #footer>
        <n-space justify="end" wrap>
          <n-button :loading="testing" :disabled="writing" @click="testConnection">{{ tr('测试连接') }}</n-button>
          <n-button :disabled="submitting" @click="formVisible = false">{{ tr('取消') }}</n-button>
          <n-button type="primary" :loading="writing" :disabled="testing" @click="saveForm">{{ tr('保存') }}</n-button>
        </n-space>
      </template>
    </n-modal>
</template>

<style scoped>
.settings-list {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-2);
}
.settings-card__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--rt-space-3);
  min-inline-size: 0;
}
.settings-card__info {
  min-inline-size: 0;
  flex: 1 1 280px;
}
.settings-card__actions {
  flex-shrink: 0;
}
.settings-form {
  padding-inline-end: var(--rt-space-1);
}
.settings-inline-field {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
  inline-size: 100%;
  min-inline-size: 0;
}
.settings-flex-input {
  flex: 1 1 220px;
  min-inline-size: 0;
}
.settings-key-link {
  flex-shrink: 0;
}
.settings-pair {
  inline-size: 100%;
}
.settings-unit-select {
  inline-size: 96px;
  flex-shrink: 0;
}
.settings-alert {
  margin-block-end: var(--rt-space-3);
}
.settings-field-hint {
  margin-block-start: calc(-1 * var(--rt-space-2));
  margin-block-end: var(--rt-space-3);
}
.settings-cache-item {
  margin-block-start: var(--rt-space-3);
}
</style>
