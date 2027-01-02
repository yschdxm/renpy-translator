<script setup lang="ts">
import { NCard, NInputNumber, NSelect, NSpace, NSwitch, NText } from 'naive-ui'
import { tr } from '../i18n'
import type { useTranslationOptions } from '../composables/useTranslationOptions'

const props = defineProps<{ options: ReturnType<typeof useTranslationOptions> }>()
const { translatePreset, translateFlags, contextLines, savingOptions, contextLinesLabel,
  batchLinesLabel, presetHints, presetOptions, profileOptions, applyPreset, setFlag, setContextLines } = props.options
</script>

<template>
  <n-card size="small" style="margin-bottom: 10px">
    <n-space vertical>
      <n-space align="center">
        <n-text class="rt-fs12">{{ tr('模式') }}</n-text>
        <n-select
          :value="translatePreset" size="small" style="width: 110px"
          :options="presetOptions" :disabled="savingOptions"
          @update:value="applyPreset"
        />
        <n-text depth="3" class="rt-fs12">{{ tr(presetHints[translatePreset]) }}</n-text>
      </n-space>
      <n-space align="center" wrap>
        <n-space align="center">
          <n-text class="rt-fs12">{{ tr('术语提取') }}</n-text>
          <n-switch :value="translateFlags.term_extract" size="small"
                    :disabled="savingOptions"
                    @update:value="(v: boolean) => setFlag('term_extract', v)" />
        </n-space>
      <n-space align="center">
        <n-text class="rt-fs12" :title="tr('术语表') + ' + ' + tr('内置 UI 字符串参考')">{{ tr('术语表注入') }}</n-text>
        <n-switch :value="translateFlags.glossary" size="small"
                  :disabled="savingOptions"
                  @update:value="(v: boolean) => setFlag('glossary', v)" />
      </n-space>
      <n-space align="center">
        <n-text class="rt-fs12">{{ tr('人名表') }}</n-text>
        <n-switch :value="translateFlags.names" size="small"
                  :disabled="savingOptions"
                  @update:value="(v: boolean) => setFlag('names', v)" />
      </n-space>
      <n-space align="center">
        <n-text class="rt-fs12">{{ tr('风格指南') }}</n-text>
        <n-switch :value="translateFlags.style_guide" size="small"
                  :disabled="savingOptions"
                  @update:value="(v: boolean) => setFlag('style_guide', v)" />
      </n-space>
        <n-space align="center">
          <n-text class="rt-fs12">{{ tr('角色特征') }}</n-text>
          <n-select
            :value="translateFlags.character_profile" size="small" style="width: 120px"
            :options="profileOptions" :disabled="savingOptions"
            @update:value="(v: string) => setFlag('character_profile', v)"
          />
        </n-space>
      </n-space>
      <n-space align="center" wrap>
        <n-space align="center">
          <n-text class="rt-fs12">{{ tr('上下文') }}</n-text>
          <n-switch :value="translateFlags.context" size="small"
                    :disabled="savingOptions"
                    @update:value="(v: boolean) => setFlag('context', v)" />
        </n-space>
        <n-space align="center">
          <n-text class="rt-fs12">{{ contextLinesLabel }}</n-text>
          <n-input-number
            :value="contextLines" size="small" style="width: 96px"
            :min="0" :max="200" :precision="0"
            :disabled="!translateFlags.context || savingOptions"
            @update:value="setContextLines"
          />
        </n-space>
        <n-space align="center">
          <n-text class="rt-fs12">{{ batchLinesLabel }}</n-text>
          <n-text depth="3" class="rt-fs12">{{ tr('自动调整') }}</n-text>
        </n-space>
      </n-space>
      <n-text depth="3" class="rt-fs12">
        {{ tr('单句取前后各最多') }} {{ contextLines }} {{ tr('条，批量只取批首前文。可用空间不足时会减少。') }}
      </n-text>
    </n-space>
  </n-card>
</template>
