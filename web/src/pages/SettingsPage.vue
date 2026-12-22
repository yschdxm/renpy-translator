<script setup lang="ts">
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 模型配置页：仅 AI 模型（SDK/数据目录在路径配置，MCP 在 MCP 接入） */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert, NButton, NCard, NCollapse, NCollapseItem, NEmpty, NForm, NFormItem, NInput,
  NInputNumber, NModal, NSelect, NSpace, NSwitch, NTag, NText, useMessage,
} from 'naive-ui'
import { AddOutline, RefreshOutline } from '@vicons/ionicons5'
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
import PageHeader from '../components/PageHeader.vue'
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
  { label: '自定义 OpenAI 兼容接口', value: 'custom' },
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
    message.info('当前数值无法在该单位下精确整除，已保留为 Tokens 显示')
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
    message.info('当前数值无法在该单位下精确整除，已保留为 Tokens 显示')
  }
}

function onProviderChange(provider: string) {
  onlineModels.value = []
  thinkingNormalized.value = false
  modelVerifyHint.value = true
  form.explicit_cache = false
  if (provider === 'custom') {
    form.provider = 'custom'
    if (!formEditing.value) form.name = '自定义配置'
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

async function fetchModels() {
  modelsLoading.value = true
  try {
    const data = await api.post<{ models: string[] }>(
      '/api/configs/models', { ...form })
    onlineModels.value = data.models
    if (data.models.length) toastOk(message, `已获取 ${data.models.length} 个模型`)
    else message.info('接口返回的模型列表为空，请手动输入模型 ID')
  } catch (e) {
    toastError(message, e)
  } finally {
    modelsLoading.value = false
  }
}

async function refresh() {
  configs.value = await api.get<ModelConfig[]>('/api/configs')
}

function openCreate() {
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
  const editingName = c.name
  try {
    // 列表里的是掩码，编辑时回显真实 key
    const { api_key } = await api.get<{ api_key: string }>(
      `/api/configs/${encodeURIComponent(c.name)}/key`)
    if (formEditing.value === editingName && form.api_key === editingOriginalKey.value) {
      editingOriginalKey.value = api_key
      form.api_key = api_key
    }
  } catch (e) {
    toastError(message, e)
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
    message.warning(ctxParsed.error || '请填写有效的「上下文窗口」')
    return false
  }
  const outParsed = parseTokensInput(outputValue.value, outputUnit.value, '最大输出长度')
  if (outParsed.error || outParsed.tokens === null) {
    message.warning(outParsed.error || '请填写有效的「最大输出长度」')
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
  if (!validateBeforeSubmit()) return
  try {
    if (formEditing.value) {
      await api.put(`/api/configs/${encodeURIComponent(formEditing.value)}`, submitPayload())
    } else {
      await api.post('/api/configs', submitPayload())
    }
    formVisible.value = false
    emit('saved')
    toastOk(message, '配置已保存')
    await refresh()
  } catch (e) {
    toastError(message, e)
  }
}

async function removeConfig(c: ModelConfig) {
  try {
    await api.del(`/api/configs/${encodeURIComponent(c.name)}`)
    toastOk(message, '配置已删除')
    await refresh()
  } catch (e) {
    toastError(message, e)
  }
}

async function activateConfig(c: ModelConfig) {
  try {
    await api.post(`/api/configs/${encodeURIComponent(c.name)}/activate`)
    toastOk(message, `已激活: ${c.name}`)
    await refresh()
  } catch (e) {
    toastError(message, e)
  }
}

async function testConnection() {
  if (!validateBeforeSubmit()) return
  testing.value = true
  try {
    const result = await api.post<{ model: string; response: string }>(
      '/api/configs/test', submitPayload())
    toastOk(message, `连接成功（${result.model}）`)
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
    }),
  ])
})
if (!props.embedded) usePageScroll(refresh)
</script>

<template>
  <page-shell v-if="!embedded">
    <template #head>
      <page-header title="模型配置" help-section="1">
        <template #actions>
          <n-button size="small" type="primary" :render-icon="renderIcon(AddOutline)"
                    @click="openCreate">新建配置</n-button>
          <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)"
                    title="刷新" @click="refresh" />
        </template>
      </page-header>
    </template>

    <div class="page-narrow">
    <n-text depth="3" class="page-hint">
      已激活的配置对所有项目全局生效，保存后立即应用。
      Ren'Py SDK 与数据目录见「路径配置」；AI 编程助手接入见「MCP 接入」。
    </n-text>

    <n-empty v-if="!configs.length" description="暂无模型配置" style="margin: 40px 0" />

    <n-card v-for="c in configs" :key="c.name" size="small" style="margin-bottom: 8px">
      <n-space align="center" justify="space-between">
        <n-space align="center">
          <n-text strong>{{ c.name }}</n-text>
          <n-tag v-if="c.is_active" size="small" type="success">已激活</n-tag>
          <n-tag v-if="c.capacity_valid === false" size="small" type="warning">需补全容量</n-tag>
          <n-tag size="small" :bordered="false">{{ c.model }}</n-tag>
          <n-text depth="3" class="rt-fs12">
            窗口 {{ formatTokensBrief(c.max_context) }} · 输出 {{ formatTokensBrief(c.max_tokens) }}
          </n-text>
          <n-text depth="3" class="rt-fs12">{{ c.api_base }}</n-text>
        </n-space>
        <n-space>
          <n-button v-if="!c.is_active" size="small" type="primary" secondary
                    @click="activateConfig(c)">激活</n-button>
          <n-button size="small" @click="openEdit(c)">编辑</n-button>
          <PersistentConfirm @positive-click="removeConfig(c)">
            <template #trigger>
              <n-button size="small" type="error" quaternary>删除</n-button>
            </template>
            确定删除配置「{{ c.name }}」？
          </PersistentConfirm>
        </n-space>
      </n-space>
    </n-card>

    </div>
  </page-shell>
    <n-modal :mask-closable="false" v-model:show="formVisible" preset="card"
             :title="formEditing ? '编辑配置' : '新建配置'" style="width: min(560px, 96vw)">
      <n-form label-placement="left" label-width="110">
        <n-form-item label="名称">
          <n-input v-model:value="form.name" :disabled="!!formEditing" />
        </n-form-item>
        <n-form-item label="服务商">
          <n-select
            v-model:value="form.provider" :options="providerOptions"
            @update:value="onProviderChange"
          />
        </n-form-item>
        <n-form-item v-if="form.provider === 'custom'" label="API Base">
          <n-input v-model:value="form.api_base" @update:value="onApiBaseChange" />
        </n-form-item>
        <n-form-item label="API Key">
          <n-input v-model:value="form.api_key" type="password" show-password-on="click"
                   placeholder="sk-..." @update:value="onApiKeyChange" />
          <n-button
            v-if="currentPreset?.api_key_url" text size="tiny" type="primary"
            style="margin-left: 8px" @click="openUrl(currentPreset.api_key_url)"
          >获取 API Key</n-button>
        </n-form-item>
        <n-form-item label="模型">
          <n-space align="center" style="width: 100%">
            <n-select
              v-model:value="form.model" :options="currentModelOptions"
              filterable tag placeholder="选择或输入模型 ID" style="width: 260px"
              @update:value="onModelChange"
            />
            <n-button size="small" :loading="modelsLoading" @click="fetchModels">
              获取模型列表
            </n-button>
          </n-space>
        </n-form-item>
        <n-text v-if="!form.model.trim()" depth="3" style="display: block; font-size: 12px; margin: -12px 0 12px">
          当前服务商没有内置默认模型，请获取模型列表或手动输入模型 ID。
        </n-text>
        <n-alert v-if="modelVerifyHint" type="info" :show-icon="false" style="margin-bottom: 12px">
          已切换服务商或模型，请核对下方的上下文窗口与最大输出长度（程序不会按模型名称猜测容量）。
        </n-alert>
        <n-form-item label="上下文窗口" required>
          <n-space :wrap="false" style="width: 100%">
            <n-input-number
              :value="contextValue"
              :min="0"
              :show-button="false"
              placeholder="按模型服务实际容量填写"
              style="flex: 1"
              @update:value="onContextValueChange"
            />
            <n-select
              :value="contextUnit"
              :options="TOKEN_UNIT_OPTIONS"
              style="width: 96px"
              @update:value="onContextUnitChange"
            />
          </n-space>
        </n-form-item>
        <n-text depth="3" style="display: block; margin: -14px 0 12px 110px; font-size: 12px">
          模型服务实际提供的总窗口容量（1 K = 1,024 Tokens，1 M = 1,048,576 Tokens）；本地模型按实际加载值填写。
        </n-text>
        <n-form-item label="最大输出长度" required>
          <n-space :wrap="false" style="width: 100%">
            <n-input-number
              :value="outputValue"
              :min="0"
              :show-button="false"
              placeholder="单次允许的最大输出"
              style="flex: 1"
              @update:value="onOutputValueChange"
            />
            <n-select
              :value="outputUnit"
              :options="TOKEN_UNIT_OPTIONS"
              style="width: 96px"
              @update:value="onOutputUnitChange"
            />
          </n-space>
        </n-form-item>
        <n-text depth="3" style="display: block; margin: -14px 0 14px 110px; font-size: 12px">
          单次请求允许的最大输出 Token 数（包含服务商计入额度的思考消耗），用于生成上限与动态分批约束。
        </n-text>
        <n-collapse>
          <n-collapse-item title="高级设置" name="advanced">
            <n-form-item label="温度">
              <n-input-number v-model:value="form.temperature" :step="0.05" clearable
                              :disabled="temperatureManaged"
                              placeholder="留空则使用模型默认值" style="width: 100%" />
            </n-form-item>
            <n-text v-if="temperatureManaged" depth="3" style="display: block; font-size: 12px; margin: -12px 0 16px">
              当前服务商的思考模式由模型管理采样温度，此设置不会发送。
            </n-text>
            <n-form-item label="思考模式">
              <n-select v-model:value="form.thinking" :options="currentThinkingOptions" />
            </n-form-item>
            <n-text depth="3" style="display: block; font-size: 12px; margin-top: -12px">
              <template v-if="form.provider === 'custom'">
                自定义接口使用通用 thinking 参数。接口不支持时『测试连接』会报错，
                改回默认值即可。
              </template>
              <template v-else>
                仅当前模型明确支持的思考模式可选，未验证模型跟随默认行为。
              </template>
              思考内容计入最大输出长度，所有翻译与审查功能均沿用此设置。
            </n-text>
            <n-text v-if="thinkingNormalized" type="warning" style="display: block; font-size: 12px; margin-top: 6px">
              原配置的思考模式不适用于当前模型，已改为跟随默认。
            </n-text>
            <template v-if="currentCachePolicy">
              <n-form-item label="显式缓存" style="margin-top: 12px">
                <n-switch v-model:value="form.explicit_cache" />
              </n-form-item>
              <n-text depth="3" style="display: block; font-size: 12px; margin-top: -12px">
                默认关闭。可复用前缀达到估算门槛后才启用，实际计量由服务商决定。
                最低长度 {{ currentCachePolicy.min_tokens.toLocaleString() }} Token，
                有效期 {{ formatCacheTtl(currentCachePolicy.ttl_seconds) }}。
                {{ currentCachePolicy.pricing }}
              </n-text>
            </template>
          </n-collapse-item>
        </n-collapse>
      </n-form>
      <template #footer>
        <n-space justify="end">
          <n-button :loading="testing" @click="testConnection">测试连接</n-button>
          <n-button @click="formVisible = false">取消</n-button>
          <n-button type="primary" @click="saveForm">保存</n-button>
        </n-space>
      </template>
    </n-modal>
</template>
