import type { SelectOption as NaiveSelectOption } from 'naive-ui'

export type SelectOption = NaiveSelectOption

export interface ProviderModel {
  id: string
  max_context: number
  thinking_modes: string[]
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
  max_context: number
  thinking: string
}

const THINKING_LABELS: Record<string, string> = {
  default: '跟随模型默认（不发参数）',
  enabled: '开启',
  disabled: '关闭',
}

/** 只在用户主动选择服务商时调用；编辑旧配置不得用它覆盖用户值。 */
export function applyProviderDefaults(
  form: ProviderDefaultsForm, preset: ProviderPreset, preserveName = false,
): void {
  if (!preserveName) form.name = preset.name
  form.api_base = preset.api_base
  form.model = preset.models[0]?.id ?? ''
  form.max_context = preset.models[0]?.max_context ?? 32
  form.thinking = 'default'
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
  return model.trim() ? '' : '请获取模型列表或手动输入模型 ID'
}

export function normalizeThinkingForModel(
  form: { thinking: string }, preset: ProviderPreset | null, model: string,
): void {
  const allowed = thinkingOptions(preset, model).map((o) => o.value)
  if (!allowed.includes(form.thinking)) form.thinking = 'default'
}
