<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQualityReview } from '../composables/useQualityReview'
import {
  NButton, NCheckbox, NEmpty, NInput, NModal, NPagination, NSelect, NSpace,
  NSpin, NTag, NText,
} from 'naive-ui'
import { tr, uiLocale } from '../i18n'
import PersistentConfirm from './PersistentConfirm.vue'
import { ruleLabels, type QualityKind } from '../lib/quality'

const opener = ref<InstanceType<typeof NButton>>()
const panel = ref<HTMLElement>()
function enterReview() {
  if (!panel.value?.contains(document.activeElement)) panel.value?.focus({ preventScroll: true })
}
function leaveReview() {
  if (active.value && !visible.value) opener.value?.$el.focus({ preventScroll: true })
}

const props = defineProps<{ kind: QualityKind; count?: number }>()
const emit = defineEmits<{ changed: [] }>()
const title = computed(() => tr({ name: '人名', dialogue: '对话', ui: '字符串' }[props.kind]))
const {
  session, active, visible, failed, checked, loading, busy, stopping, progress, discard, modelRevision,
  selected, page, size, filter, ignored, options, filtered, shown, chosen, confirmSelection,
  rows, load, requestClose, select, revise, confirmDiscard, cancelDiscard, clearFilter, pendingDraft
} = useQualityReview(props, () => emit('changed'))
</script>

<template>
  <n-button ref="opener" size="small" :text="count !== undefined" type="primary" :secondary="count === undefined"
    :data-quality="kind" @click="load">
    {{ count === undefined ? tr('译文检查') : title + ' ' + count }}
    <span v-if="pendingDraft" :title="tr('存在未保存修改')"> *</span>
  </n-button>
  <n-modal :show="visible && active" :title="tr('译文检查') + ' · ' + title"
    role="dialog" :aria-label="tr('译文检查') + ' · ' + title" @after-enter="enterReview" @after-leave="leaveReview"
    preset="card" class="quality-modal" style="width: min(920px, 96vw)" :mask-closable="false"
    :close-on-esc="!busy && !discard" :closable="!busy || stopping" @update:show="requestClose">
    <div ref="panel" tabindex="-1" class="quality-panel">
      <n-space vertical>
        <n-space align="center">
          <n-select v-model:value="filter" :options="options" size="small" style="width: 190px"
            :aria-label="tr('筛选')" :input-props="{ 'aria-label': tr('筛选') }" :disabled="busy || loading" />
          <n-checkbox v-model:checked="ignored" :disabled="busy || loading">{{ tr('已忽略') }}</n-checkbox>
          <n-button size="small" :disabled="busy || loading" @click="load">{{ tr('刷新') }}</n-button>
          <persistent-confirm :key="chosen.map(r => r.id + ':' + r.revision).join(',')"
            v-if="active && !loading && session.hasTranslator && modelRevision && !ignored && chosen.length && !busy"
            :on-positive-click="confirmSelection">
            <template #trigger>
              <n-button size="small">{{ tr('AI 重译') }} ({{ chosen.length }})</n-button>
            </template>
            {{ tr('仅生成草稿，可能产生费用') }} ({{ chosen.length }})
            <div class="modal-scroll">{{ chosen.map(r => '#' + r.id).join(' · ') }}</div>
          </persistent-confirm>
          <n-button v-if="progress" size="small" :disabled="stopping" @click="stopping = true">
            {{ stopping ? tr('正在等待当前批次') : tr('停止') }} {{ progress }}
          </n-button>
          <n-pagination v-if="filtered.length > size" v-model:page="page" :page-size="size" :disabled="loading"
            :item-count="filtered.length" :page-slot="5" size="small" />
          <n-text>{{ filtered.length }}</n-text>
        </n-space>
        <n-spin :show="loading">
          <n-text v-if="failed && rows.length" type="warning">{{ tr('刷新失败，仍显示上次结果') }}</n-text>
          <n-text v-else-if="!loading && session.hasTranslator && rows.length && !modelRevision" type="warning" role="alert">
            {{ tr('审查范围或配置已变化，请重新预览') }}
          </n-text>
          <n-empty v-if="failed && !rows.length" :description="tr('检查失败')" />
          <n-empty v-else-if="!loading && !shown.length && (ignored || filter)" :description="tr('当前筛选没有匹配的文本')">
            <template #extra><n-button size="small" :disabled="busy" @click="clearFilter">{{ tr('清除筛选') }}</n-button></template>
          </n-empty>
          <n-empty v-else-if="!loading && !shown.length" :description="checked ? tr('未发现异常') : tr('暂无已译条目')" />
          <div :key="page + filter + ignored" class="quality-list" :aria-busy="loading">
            <section v-for="row in shown" :key="row.revision + String(!!row.stale)" class="quality-row">
              <n-space align="center">
                <n-checkbox v-if="session.hasTranslator && !ignored && !row.stale && !row.grouped" :checked="selected.includes(row.id)"
                  :disabled="busy || loading || !modelRevision || row.draft !== row.translation" :aria-label="tr('AI 重译') + ' #' + row.id"
                  @update:checked="v => select(row, v)" />
                <n-text depth="3" class="rt-fs12">#{{ row.id }} {{ row.speaker }}
                  <bdi v-if="row.file">{{ row.file }}:{{ row.line }}</bdi>
                </n-text>
                <n-text v-if="row.error" type="error" class="rt-fs12">{{ tr('错误') }}</n-text>
                <n-tag v-for="code in row.issues" :key="code" size="small"
                  :type="row.error && ['markup', 'empty', 'format'].includes(code) ? 'error' : ['same','long'].includes(code) ? 'info' : 'warning'">
                  {{ tr(ruleLabels[code]) }}
                </n-tag>
              </n-space>
              <template v-if="uiLocale === 'zh-Hans'">
                <div v-for="reason in new Set(row.reasons)" :key="reason" class="rt-warning rt-fs12">{{ reason }}</div>
              </template>
              <div v-if="row.markers?.some(list => list.length)" class="rt-fs13 rt-t2">
                {{ tr('原文：') }} <bdi>{{ row.markers[0].join(' · ') || '—' }}</bdi>
                {{ tr('保存的译文') }} · <bdi>{{ row.markers[1].join(' · ') || '—' }}</bdi>
              </div>
              <div class="source">{{ tr('原文：') }}<bdi>{{ row.original }}</bdi></div>
              <div v-if="row.draft !== row.translation" class="source rt-t3">{{ tr('保存的译文') }} · <bdi>{{ row.translation }}</bdi></div>
              <n-text v-if="row.grouped" type="warning">{{ tr('同名组请在人名页修改') }}</n-text>
              <n-text v-if="row.stale" type="warning">{{ tr('原句已变化，请刷新') }}</n-text>
              <n-text v-if="row.uncertain" type="warning">{{ tr('AI 重译') }} · {{ tr('失败') }} #{{ row.id }}</n-text>
              <n-input v-model:value="row.draft" :input-props="{ 'aria-label': tr('修订译文') + ' #' + row.id }"
                type="textarea" :autosize="{ minRows: 1, maxRows: 6 }"
                :disabled="busy || loading || ignored" :readonly="row.stale || row.grouped" :placeholder="tr('修订译文')" @update:value="select(row, false)" />
              <n-space justify="end">
                <n-button v-if="ignored" size="small" :disabled="busy || loading" @click="revise(row, 'restore')">{{ tr('恢复') }}</n-button>
                <template v-else>
                  <n-button v-if="row.draft !== row.translation" size="small" :disabled="busy || loading"
                    @click="row.draft = row.translation; row.conflict = false; if (row.stale) load()">{{ tr('取消') }}</n-button>
                  <n-button v-else-if="!row.error && !row.stale" size="small" :disabled="busy || loading" @click="revise(row, 'ignore')">{{ tr('忽略') }}</n-button>
                  <n-button size="small" type="primary" :disabled="busy || loading || row.stale || row.grouped || !row.draft.trim() || row.draft === row.translation"
                    @click="revise(row, 'save')">{{ row.conflict ? tr('确认覆盖') : tr('保存') }}</n-button>
                </template>
              </n-space>
            </section>
          </div>
        </n-spin>
      </n-space>
    </div>
  </n-modal>
  <!-- 取消是首个可聚焦操作，Esc 与取消都保留草稿并中止离开。 -->
  <n-modal :show="discard && active" @update:show="cancelDiscard" preset="dialog" :closable="false"
    :mask-closable="false" :title="tr('放弃未保存的修改？')" :aria-label="tr('放弃未保存的修改？')"
    :positive-text="tr('确认')" :negative-text="tr('取消')" @positive-click="confirmDiscard" />
</template>

<style scoped>
.quality-list { max-height: min(59vh, calc(100dvh - 260px)); overflow: auto; overflow-wrap: anywhere; }
.quality-row { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--rt-space-2); padding: var(--rt-space-3); }
.quality-row + .quality-row { border-top: 1px solid var(--rt-border); }
.source { white-space: pre-wrap; }
</style>
