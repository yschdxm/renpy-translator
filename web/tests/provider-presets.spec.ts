import { describe, expect, it } from 'vitest'
import {
  applyProviderDefaults, explicitCachePolicy, formatCacheTtl, modelOptions,
  modelSelectionError, normalizeThinkingForModel, thinkingOptions,
  type ProviderPreset,
} from '../src/composables/providerPresets'

const preset: ProviderPreset = {
  id: 'dashscope', name: '阿里云百炼',
  api_base: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
  api_key_url: '', models_url: '',
  models: [{
    id: 'qwen3.8-flash', max_context: 128,
    thinking_modes: ['default', 'enabled', 'disabled'],
  }],
  thinking_style: 'dashscope', thinking_modes: ['default'],
}

describe('服务商预设表单', () => {
  it('选择预设时填默认地址、模型和名称，不猜测容量也不动其他高级字段', () => {
    const form = {
      name: '', api_base: '', model: '', max_context: null as number | null,
      thinking: 'default', temperature: 0.4,
    }
    applyProviderDefaults(form, preset)
    expect(form.api_base).toBe(preset.api_base)
    expect(form.model).toBe('qwen3.8-flash')
    expect(form.max_context).toBeNull()
    expect(form.name).toBe('阿里云百炼')
    expect(form.temperature).toBe(0.4)
  })

  it('编辑已有配置时保留配置名称', () => {
    const form = {
      name: '我的配置', api_base: '', model: '', max_context: 8,
      thinking: 'default', temperature: 0.4, batch_lines: 77,
    }
    applyProviderDefaults(form, preset, true)
    expect(form.name).toBe('我的配置')
    expect(form.model).toBe('qwen3.8-flash')
  })

  it('在线模型与当前手工模型合并去重', () => {
    expect(modelOptions(preset, ['z-model', 'qwen3.8-flash'], 'manual-model')
      .map((o) => o.value)).toEqual([
        'qwen3.8-flash', 'z-model', 'manual-model',
      ])
  })

  it('未验证模型只有默认思考，自定义保留完整选项', () => {
    expect(thinkingOptions(preset, 'online-unknown').map((o) => o.value)).toEqual(['default'])
    expect(thinkingOptions(preset, 'qwen3.8-flash').map((o) => o.value)).toEqual([
      'default', 'enabled', 'disabled',
    ])
    expect(thinkingOptions(null, 'any').map((o) => o.value)).toEqual([
      'default', 'enabled', 'disabled',
    ])
  })

  it('空模型在保存或测试前必须提示', () => {
    expect(modelSelectionError('')).toContain('模型')
    expect(modelSelectionError('qwen3.8-flash')).toBe('')
  })

  it('旧配置不兼容思考值归一，其他高级值保持不变', () => {
    const form = { thinking: 'enabled', max_context: 8 }
    normalizeThinkingForModel(form, preset, 'online-unknown')
    expect(form.thinking).toBe('default')
    expect(form.max_context).toBe(8)
  })

  it('切换服务商预设时重置 explicit_cache 为 false', () => {
    const form = {
      name: '', api_base: '', model: '', max_context: null as number | null,
      thinking: 'default', explicit_cache: true,
    }
    applyProviderDefaults(form, preset)
    expect(form.explicit_cache).toBe(false)
  })

  it('explicitCachePolicy 仅在端点一致且策略完整时返回', () => {
    const policy = { min_tokens: 1024, ttl_seconds: 300, pricing: '按输入 125% 计费' }
    const cachedPreset: ProviderPreset = {
      ...preset,
      models: [
        { id: 'qwen3.8-flash', max_context: 128, thinking_modes: ['default'], explicit_cache: policy },
        { id: 'qwen-bad', max_context: 128, thinking_modes: ['default'], explicit_cache: { min_tokens: 0, ttl_seconds: 300, pricing: 'x' } },
        { id: 'qwen-empty-pricing', max_context: 128, thinking_modes: ['default'], explicit_cache: { min_tokens: 1024, ttl_seconds: 300, pricing: '  ' } },
      ],
    }
    expect(explicitCachePolicy(cachedPreset, 'HTTPS://DASHSCOPE.ALIYUNCS.COM/compatible-mode/v1/', 'qwen3.8-flash')).toEqual(policy)
    expect(explicitCachePolicy(null, cachedPreset.api_base, 'qwen3.8-flash')).toBeNull()
    expect(explicitCachePolicy(cachedPreset, 'http://dashscope.aliyuncs.com/compatible-mode/v1', 'qwen3.8-flash')).toBeNull()
    expect(explicitCachePolicy(cachedPreset, `${cachedPreset.api_base}?proxy=1`, 'qwen3.8-flash')).toBeNull()
    expect(explicitCachePolicy(cachedPreset, `${cachedPreset.api_base}#frag`, 'qwen3.8-flash')).toBeNull()
    expect(explicitCachePolicy(cachedPreset, 'not-a-url', 'qwen3.8-flash')).toBeNull()
    expect(explicitCachePolicy(cachedPreset, cachedPreset.api_base, 'qwen-plus')).toBeNull()
    expect(explicitCachePolicy(cachedPreset, cachedPreset.api_base, 'qwen-bad')).toBeNull()
    expect(explicitCachePolicy(cachedPreset, cachedPreset.api_base, 'qwen-empty-pricing')).toBeNull()
  })

  it('formatCacheTtl 正确格式化秒、分钟、小时', () => {
    expect(formatCacheTtl(45)).toBe('45 秒')
    expect(formatCacheTtl(300)).toBe('5 分钟')
    expect(formatCacheTtl(3600)).toBe('1 小时')
    expect(formatCacheTtl(90)).toBe('90 秒')
  })
})
