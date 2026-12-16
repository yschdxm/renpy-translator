<script setup lang="ts">
/** 模型配置页：仅 AI 模型（SDK/数据目录在路径配置，MCP 在 MCP 接入） */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton, NCard, NCollapse, NCollapseItem, NEmpty, NForm, NFormItem, NInput,
  NInputNumber, NModal, NPopconfirm, NSelect, NSpace, NTag, NText, useMessage,
} from 'naive-ui'
import { AddOutline, RefreshOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { openUrl } from '../api/native'
import {
  applyProviderDefaults, modelOptions, modelSelectionError, normalizeThinkingForModel, thinkingOptions,
  type ProviderPreset,
} from '../composables/providerPresets'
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
  context_lines: number
  timeout: number
  max_context: number
  batch_lines: number
  thinking: string
  is_active?: boolean
}

const configs = ref<ModelConfig[]>([])

const emptyForm = (): ModelConfig => ({
  name: 'DeepSeek', provider: 'deepseek', api_base: 'https://api.deepseek.com',
  api_key: '', model: 'deepseek-flash', temperature: null, max_tokens: null,
  context_lines: 3, timeout: 600, max_context: 128, batch_lines: 100,
  thinking: 'default',
})

const formVisible = ref(false)
// 外壳缓存本页实例，缓存实例的监听仍会触发：路由触发的弹窗只在激活时响应，
// 停用时关掉表单（渲染在 body 下，不随实例 DOM 一起被摘掉）
const { isActive } = usePageActivation(() => { formVisible.value = false })
const formEditing = ref('')   // 非空 = 编辑已有配置
const form = reactive<ModelConfig>(emptyForm())
const testing = ref(false)
const presets = ref<ProviderPreset[]>([])
const onlineModels = ref<string[]>([])
const modelsLoading = ref(false)
const thinkingNormalized = ref(false)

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
const temperatureManaged = computed(() => currentPreset.value?.temperature_managed === true)

function onProviderChange(provider: string) {
  onlineModels.value = []
  thinkingNormalized.value = false
  if (provider === 'custom') {
    form.provider = 'custom'
    form.name = '自定义配置'
    return
  }
  const preset = presets.value.find((p) => p.id === provider)
  if (preset) applyProviderDefaults(form, preset, !!formEditing.value)
}

function onModelChange() {
  const capability = currentPreset.value?.models.find((m) => m.id === form.model)
  if (capability) form.max_context = capability.max_context
  form.thinking = 'default'
  thinkingNormalized.value = false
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
  onlineModels.value = []
  thinkingNormalized.value = false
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
  Object.assign(form, c)
  formEditing.value = c.name
  onlineModels.value = []
  const previousThinking = form.thinking
  normalizeThinkingForModel(form, currentPreset.value, form.model)
  thinkingNormalized.value = form.thinking !== previousThinking
  formVisible.value = true
  try {
    // 列表里的是掩码，编辑时回显真实 key
    const { api_key } = await api.get<{ api_key: string }>(
      `/api/configs/${encodeURIComponent(c.name)}/key`)
    form.api_key = api_key
  } catch (e) {
    toastError(message, e)
  }
}

function ensureModelSelected() {
  const error = modelSelectionError(form.model)
  if (error) {
    message.warning(error)
    return false
  }
  return true
}

async function saveForm() {
  if (!ensureModelSelected()) return
  try {
    if (formEditing.value) {
      await api.put(`/api/configs/${encodeURIComponent(formEditing.value)}`, { ...form })
    } else {
      await api.post('/api/configs', { ...form })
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
  if (!ensureModelSelected()) return
  testing.value = true
  try {
    const result = await api.post<{ model: string; response: string }>(
      '/api/configs/test', { ...form })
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
          <n-tag size="small" :bordered="false">{{ c.model }}</n-tag>
          <n-text depth="3" style="font-size: 12px">{{ c.api_base }}</n-text>
        </n-space>
        <n-space>
          <n-button v-if="!c.is_active" size="small" type="primary" secondary
                    @click="activateConfig(c)">激活</n-button>
          <n-button size="small" @click="openEdit(c)">编辑</n-button>
          <n-popconfirm @positive-click="removeConfig(c)">
            <template #trigger>
              <n-button size="small" type="error" quaternary>删除</n-button>
            </template>
            确定删除配置「{{ c.name }}」？
          </n-popconfirm>
        </n-space>
      </n-space>
    </n-card>

    </div>
  </page-shell>
    <n-modal v-model:show="formVisible" preset="card"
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
          <n-input v-model:value="form.api_base" />
        </n-form-item>
        <n-form-item label="API Key">
          <n-input v-model:value="form.api_key" type="password" show-password-on="click"
                   placeholder="sk-..." />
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
        <n-text v-if="!form.model.trim()" depth="3" style="font-size: 12px; margin: -12px 0 12px">
          当前服务商没有内置默认模型，请获取模型列表或手动输入模型 ID。
        </n-text>
        <n-collapse>
          <n-collapse-item title="高级设置" name="advanced">
        <n-form-item label="温度">
          <n-input-number v-model:value="form.temperature" :step="0.05" clearable
                          :disabled="temperatureManaged"
                          placeholder="留空则使用模型默认值" style="width: 100%" />
        </n-form-item>
        <n-text v-if="temperatureManaged" depth="3" style="font-size: 12px; margin: -12px 0 16px">
          当前服务商的思考模式由模型管理采样温度，此设置不会发送。
        </n-text>
        <n-form-item label="max_tokens">
          <n-input-number v-model:value="form.max_tokens" clearable
                          placeholder="留空则不设上限，推荐设置，可避免输出被截断" style="width: 100%" />
        </n-form-item>
        <n-form-item label="参考台词行数">
          <n-input-number v-model:value="form.context_lines" :min="0" :precision="0" />
        </n-form-item>
        <n-text depth="3" style="display: block; margin: -12px 0 16px; font-size: 12px">
          随待译文本附带的参考台词上限，0 为不附带。单句翻译取前后各这么多行；
          批量只取前文、最多 8 行，窗口不足时还会减少。参考台词仅帮助模型理解剧情，不会在本次请求中修改其译文。
        </n-text>
        <n-form-item label="上下文窗口(K)">
          <n-input-number v-model:value="form.max_context" :min="1" :precision="0" />
        </n-form-item>
        <n-text depth="3" style="display: block; margin: -12px 0 16px; font-size: 12px">
          单次请求的总容量（1K = 1024 tokens）：提示词、人名/术语、参考台词、待译文本和模型输出共用。
          使用 LM Studio 时按模型实际加载的上下文长度填写，例如 32768 tokens 填 32；
          此处不会改变模型服务的加载设置。
        </n-text>
        <n-form-item label="每批句数">
          <n-input-number v-model:value="form.batch_lines" :min="1" :precision="0" />
        </n-form-item>
        <n-text depth="3" style="display: block; margin: -12px 0 16px; font-size: 12px">
          一次批量请求最多翻译的条数，与并发数无关；实际批次还受上下文长度与输出长度限制，长句会少于此值。
          调大可减少请求次数，但等待更久、漏译后的重试成本更高；漏译多时可调小。
        </n-text>
        <n-form-item label="超时(秒)">
          <n-input-number v-model:value="form.timeout" :min="1" :precision="0" />
        </n-form-item>
        <n-form-item label="思考模式">
          <n-select v-model:value="form.thinking" :options="currentThinkingOptions" />
        </n-form-item>
        <n-text depth="3" style="font-size: 12px; margin-top: -12px">
          <template v-if="form.provider === 'custom'">
            自定义接口使用通用 thinking 参数。接口不支持时『测试连接』会报错，
            改回默认值即可。
          </template>
          <template v-else>
            仅当前模型明确支持的思考模式可选，未验证模型跟随默认行为。
          </template>
          思考内容占输出额度，max_tokens 留空时无需额外调整。
        </n-text>
        <n-text v-if="thinkingNormalized" type="warning" style="font-size: 12px">
          原配置的思考模式不适用于当前模型，已改为跟随默认。
        </n-text>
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
