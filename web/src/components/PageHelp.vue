<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
/** 页面帮助：顶部右侧 ? 按钮，弹出说明书对应章节（与各语言手册同源）
 *  section 支持逗号分隔多章节（如 '3,7'） */
import { onDeactivated, ref, watch } from 'vue'
import { NButton, NModal, NText, NTooltip } from 'naive-ui'
import { HelpCircleOutline } from '@vicons/ionicons5'
import { pageHelp } from '../helpContent'

const props = defineProps<{ section: string }>()

const show = ref(false)
onDeactivated(() => { show.value = false })
const help = ref<{ title: string; html: string }[]>([])
const loading = ref(false)
const failed = ref(false)
const retry = ref(0)

watch([show, uiLocale, () => props.section, retry], async (_, __, onCleanup) => {
  if (!show.value) return
  let stale = false
  onCleanup(() => { stale = true })
  help.value = []
  failed.value = false
  loading.value = true
  try {
    const parts = props.section.split(',').map(s => s.trim()).filter(Boolean)
    const items = await Promise.all(parts.map(pageHelp))
    if (!stale) help.value = items.filter(item => item !== null)
  } catch {
    if (!stale) failed.value = true
  } finally {
    if (!stale) loading.value = false
  }
})
</script>

<template>
  <n-tooltip trigger="hover">
    <template #trigger>
      <n-button quaternary circle size="small" :aria-label="tr('使用说明')" @click="show = true">
        <template #icon>
          <HelpCircleOutline />
        </template>
      </n-button>
    </template>
    {{ tr('使用说明') }}
  </n-tooltip>

  <n-modal class="rt-modal-standard rt-detail-modal" :mask-closable="false" v-model:show="show" preset="card"
           :title="help.map((h) => h.title).join(' · ') || tr('使用说明')"
          >
    <div class="modal-scroll">
      <n-text v-if="loading" role="status">{{ tr('加载中…') }}</n-text>
      <n-button v-else-if="failed" @click="retry++">{{ tr('重试') }}</n-button>
      <template v-else-if="help.length">
        <template v-for="(h, i) in help" :key="h.title">
          <div v-if="i > 0" style="border-top: 1px solid var(--rt-border); margin: 16px 0" />
          <div class="help-body" v-html="h.html" />
        </template>
      </template>
      <n-text v-else depth="3">{{ tr('暂无本页说明') }}</n-text>
    </div>
  </n-modal>
</template>

<style scoped>
.help-body {
  overflow-wrap: anywhere;
}
.help-body :deep(h4) {
  margin: 14px 0 6px;
  font-size: 14px;
}
.help-body :deep(p) {
  margin: 6px 0;
  font-size: 13px;
  line-height: 1.7;
}
.help-body :deep(ul),
.help-body :deep(ol) {
  margin: 6px 0;
  padding-inline-start: 22px;
  font-size: 13px;
  line-height: 1.7;
}
.help-body :deep(li) {
  margin: 2px 0;
}
.help-body :deep(code) {
  background: var(--rt-surface3);
  border-radius: 3px;
  padding: 0 4px;
  font-size: 12px;
}
.help-body :deep(pre) {
  background: var(--rt-surface1);
  border-radius: 6px;
  padding: 10px 12px;
  overflow-x: auto;
  direction: ltr;
  font-size: 12px;
  line-height: 1.6;
}
.help-body :deep(pre code) {
  background: none;
  padding: 0;
}
.help-body :deep(blockquote) {
  margin: 8px 0;
  padding: 6px 12px;
  border-inline-start: 3px solid var(--rt-warning);
  background: var(--rt-warningBg);
  border-radius: 4px;
  font-size: 13px;
}
.help-body :deep(table) {
  border-collapse: collapse;
  margin: 8px 0;
  font-size: 13px;
}
.help-body :deep(th),
.help-body :deep(td) {
  border: 1px solid var(--rt-borderStrong);
  padding: 4px 10px;
  text-align: start;
}
.help-body :deep(hr) {
  border: none;
  border-top: 1px solid var(--rt-border);
  margin: 12px 0;
}
</style>
