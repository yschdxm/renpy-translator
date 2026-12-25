<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
import { jobActivityLabel } from '../i18n/jobActivityLabels'
/** 进度条下方的一行实时 AI 活动内容（纯文本、12px、次级文字、左侧裁切保留尾部）。
 *
 * - 仅在 AI 请求活跃阶段显示；非 AI 阶段、任务结束、立即中止或无活动时不占位
 * - 等待响应 / 仅思考状态时实时更新已等待 MM:SS
 * - 不逐字触发读屏播报（aria-live="off"），窄屏不撑宽弹窗
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { JobActivity } from '../stores/jobs'

const props = defineProps<{
  activity: JobActivity | null | undefined
  active?: boolean
}>()

const nowSec = ref(Date.now() / 1000)
let timer: ReturnType<typeof setInterval> | null = null

const needsTicker = computed(() => {
  if (!props.active || !props.activity) return false
  return ['waiting', 'heartbeat', 'thinking_state'].includes(props.activity.kind)
})

function syncTimer() {
  if (needsTicker.value) {
    nowSec.value = Date.now() / 1000
    if (timer === null) {
      timer = setInterval(() => {
        nowSec.value = Date.now() / 1000
      }, 1000)
    }
  } else if (timer !== null) {
    clearInterval(timer)
    timer = null
  }
}

watch(needsTicker, syncTimer, { immediate: true })
onBeforeUnmount(() => {
  if (timer !== null) clearInterval(timer)
})

function formatDuration(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const mm = String(Math.floor(s / 60)).padStart(2, '0')
  const ss = String(s % 60).padStart(2, '0')
  return `${mm}:${ss}`
}

const displayPrefix = computed(() => {
  const act = props.activity
  if (!act || !props.active) return ''
  if (act.kind === 'waiting' || act.kind === 'heartbeat') {
    const elapsed = formatDuration(nowSec.value - (act.started_at || nowSec.value))
    return `${tr('等待模型响应 · 已等待 ')}${elapsed}`
  }
  if (act.kind === 'thinking_state') {
    const elapsed = formatDuration(nowSec.value - (act.started_at || nowSec.value))
    const label = act.label || '模型思考中'
    return `${jobActivityLabel(label, uiLocale.value) ?? tr(label)}${tr(' · 已等待 ')}${elapsed}`
  }
  return jobActivityLabel(act.label, uiLocale.value) ?? tr(act.label || '')
})

const displayTail = computed(() => {
  const act = props.activity
  if (!act || !props.active) return ''
  if (['waiting', 'heartbeat', 'thinking_state'].includes(act.kind)) return ''
  return act.text || ''
})

const visible = computed(() => Boolean(props.active && props.activity && displayPrefix.value))
</script>

<template>
  <div v-if="visible" class="live-activity" aria-live="off">
    <span class="live-activity__label">{{ displayPrefix }}</span>
    <span v-if="displayTail" class="live-activity__sep">·</span>
    <span v-if="displayTail" class="live-activity__tail">
      <span class="live-activity__tail-inner">{{ displayTail }}</span>
    </span>
  </div>
</template>

<style scoped>
.live-activity {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
  font-size: 12px;
  line-height: 1.4;
  color: var(--rt-text3);
  overflow: hidden;
  white-space: nowrap;
  user-select: none;
}
.live-activity__label {
  flex: none;
  font-variant-numeric: tabular-nums;
}
.live-activity__sep {
  flex: none;
  opacity: 0.6;
}
/* 左侧裁切保留最新尾部，窄屏不撑宽父容器 */
.live-activity__tail {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  display: flex;
  justify-content: flex-end;
}
.live-activity__tail-inner {
  flex: none;
  white-space: nowrap;
}
</style>
