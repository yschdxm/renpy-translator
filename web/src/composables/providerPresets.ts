import { tr } from '../i18n'
import type { SelectOption as NaiveSelectOption } from 'naive-ui'

export type SelectOption = NaiveSelectOption

export interface ExplicitCachePolicy {
  min_tokens: number
  ttl_seconds: number
  pricing: string
}

export interface ProviderModel {
  id: string
  max_context: number
  thinking_modes: string[]
  explicit_cache?: ExplicitCachePolicy
}

export interface ProviderPreset {
  id: string
  name: string
  api_base: string
  api_key_url: string
  models_url: string
  models: ProviderModel[]
  thinking_style: string
  thinking_modes: string[]
  protocol?: string
  auth_style?: string
  temperature_managed?: boolean
}

interface ProviderDefaultsForm {
  name: string
  api_base: string
  model: string
  max_context?: number | null
  thinking: string
  explicit_cache?: boolean
}

const THINKING_LABELS: Record<string, string> = {
  default: '跟随模型默认（不发参数）',
  enabled: '开启',
  disabled: '关闭',
}

/** 只在用户主动选择服务商时调用；不按模型名猜测容量，编辑旧配置不得覆盖配置名称。 */
export function applyProviderDefaults(
  form: ProviderDefaultsForm, preset: ProviderPreset, preserveName = false,
): void {
  if (!preserveName) form.name = preset.name
  form.api_base = preset.api_base
  form.model = preset.models[0]?.id ?? ''
  form.thinking = 'default'
  if ('explicit_cache' in form) form.explicit_cache = false
}

export function modelOptions(
  preset: ProviderPreset | null,
  onlineModels: string[],
  currentModel: string,
): SelectOption[] {
  const ids: string[] = []
  const seen = new Set<string>()
  const add = (id: string) => {
    if (id && !seen.has(id)) {
      seen.add(id)
      ids.push(id)
    }
  }
  for (const model of preset?.models ?? []) add(model.id)
  for (const id of onlineModels) add(id)
  add(currentModel)
  return ids.map((id) => ({ label: id, value: id }))
}

export function thinkingOptions(
  preset: ProviderPreset | null, model: string,
): SelectOption[] {
  const modes = preset
    ? preset.models.find((m) => m.id === model)?.thinking_modes
      ?? preset.thinking_modes
    : ['default', 'enabled', 'disabled']
  return modes.map((mode) => ({
    label: THINKING_LABELS[mode] ?? mode, value: mode,
  }))
}

export function modelSelectionError(model: string): string {
  return model.trim() ? '' : tr('请获取模型列表或手动输入模型 ID')
}

export function normalizeThinkingForModel(
  form: { thinking: string }, preset: ProviderPreset | null, model: string,
): void {
  const allowed = thinkingOptions(preset, model).map((o) => o.value)
  if (!allowed.includes(form.thinking)) form.thinking = 'default'
}

function normalizeEndpointKey(raw: string): string | null {
  const trimmed = (raw || '').trim()
  if (!trimmed) return null
  let parsed: URL
  try {
    parsed = new URL(trimmed)
  } catch {
    return null
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null
  if (parsed.username || parsed.password || parsed.search || parsed.hash) return null
  const path = parsed.pathname.replace(/\/+$/, '')
  return `${parsed.protocol}//${parsed.host.toLowerCase()}${path}`
}

/** 仅当端点与预设一致、协议一致且模型声明了完整策略时返回显式缓存策略。 */
export function explicitCachePolicy(
  preset: ProviderPreset | null,
  apiBase: string,
  model: string,
): ExplicitCachePolicy | null {
  if (!preset) return null
  const expectedBase = normalizeEndpointKey(preset.api_base)
  const actualBase = normalizeEndpointKey(apiBase)
  if (!expectedBase || !actualBase || expectedBase !== actualBase) return null
  const policy = preset.models.find((m) => m.id === (model || '').trim())?.explicit_cache
  if (!policy) return null
  if (
    typeof policy.min_tokens !== 'number' || !Number.isFinite(policy.min_tokens) || policy.min_tokens <= 0
    || typeof policy.ttl_seconds !== 'number' || !Number.isFinite(policy.ttl_seconds) || policy.ttl_seconds <= 0
    || typeof policy.pricing !== 'string' || !policy.pricing.trim()
  ) {
    return null
  }
  return policy
}

export function formatCacheTtl(seconds: number): string {
  if (seconds >= 3600 && seconds % 3600 === 0) return `${seconds / 3600}${tr(' 小时')}`
  if (seconds >= 60 && seconds % 60 === 0) return `${seconds / 60}${tr(' 分钟')}`
  return `${seconds}${tr(' 秒')}`
}
