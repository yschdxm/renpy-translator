<script setup lang="ts">
import DiscardDraftDialog from './DiscardDraftDialog.vue'
import { computed, ref } from 'vue'
import { useQualityReview } from '../composables/useQualityReview'
import {
  NButton, NCheckbox, NEmpty, NPagination, NSelect, NSpace,
  NSpin, NTag, NText,
} from 'naive-ui'
import { tr, uiLocale } from '../i18n'
import DraftBatchBar from './DraftBatchBar.vue'
import RevisionField from './RevisionField.vue'
import ReviewModal from './ReviewModal.vue'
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
  session, active, visible, failed, checked, loading, busy, stopping, discard, modelRevision,
  selected, page, size, filter, ignored, options, filtered, shown, batch,
  rows, load, requestClose, select, revise, confirmDiscard, cancelDiscard, clearFilter, pendingDraft
} = useQualityReview(props, () => emit('changed'))
</script>

<template>
  <n-button ref="opener" size="small" :text="count !== undefined" type="primary" :secondary="count === undefined"
    :data-quality="kind" @click="load">
    {{ count === undefined ? tr('译文检查') : title + ' ' + count }}
    <span v-if="pendingDraft" :title="tr('存在未保存修改')"> *</span>
  </n-button>
  <review-modal refreshable :refresh-disabled="busy || loading" @refresh="load"
    kind="revision" :show="visible && active" :title="tr('译文检查') + ' · ' + title"
    class="quality-modal" @after-enter="enterReview" @after-leave="leaveReview"
    :block-escape="busy || discard" :locked="busy && !stopping" @close="requestClose">
    <div ref="panel" tabindex="-1" class="quality-panel">
      <n-space vertical>
        <n-space align="center">
          <n-select v-model:value="filter" :options="options" size="small" style="width: 190px"
            :aria-label="tr('筛选')" :input-props="{ 'aria-label': tr('筛选') }" :disabled="busy || loading" />
          <n-checkbox v-model:checked="ignored" :disabled="busy || loading">{{ tr('已忽略') }}</n-checkbox>
          <n-text>{{ filtered.length }} {{ tr('条') }}</n-text>
        </n-space>
        <draft-batch-bar v-if="session.hasTranslator && !ignored && filtered.length" :batch="batch" />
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
          <div :key="page + filter + ignored" class="quality-list revision-list" :aria-busy="loading">
            <section v-for="row in shown" :key="row.revision + String(!!row.stale)" class="quality-row revision-row">
              <n-space align="center">
                <n-checkbox v-if="session.hasTranslator && !ignored && !row.stale && !row.grouped" :checked="selected.has(row)"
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
              <revision-field v-model:value="row.draft" :input-props="{ 'aria-label': tr('修订译文') + ' #' + row.id }"
                :disabled="busy || loading || ignored" :readonly="row.stale || row.grouped" :placeholder="tr('修订译文')" @update:value="select(row, false)">
                <n-button v-if="ignored" size="small" :disabled="busy || loading" @click="revise(row, 'restore')">{{ tr('恢复') }}</n-button>
                <template v-else>
                  <n-button v-if="row.draft !== row.translation" size="small" :disabled="busy || loading"
                    @click="row.draft = row.translation; row.conflict = false; if (row.stale) load()">{{ tr('取消') }}</n-button>
                  <n-button v-else-if="!row.error && !row.stale" size="small" :disabled="busy || loading" @click="revise(row, 'ignore')">{{ tr('忽略') }}</n-button>
                  <n-button size="small" type="primary" :disabled="busy || loading || row.stale || row.grouped || !row.draft.trim() || row.draft === row.translation"
                    @click="revise(row, 'save')">{{ row.conflict ? tr('确认覆盖') : tr('保存') }}</n-button>
                </template>
              </revision-field>
            </section>
          </div>
        </n-spin>
      </n-space>
    </div>
    <template v-if="filtered.length > size" #footer>
      <n-space justify="center">
        <n-pagination v-model:page="page" :page-size="size" :disabled="loading || busy"
          :item-count="filtered.length" :page-slot="5" size="small" />
      </n-space>
    </template>
  </review-modal>
  <!-- Esc 和「继续编辑」都保留草稿并中止离开。 -->
  <discard-draft-dialog :show="discard && active" @cancel="cancelDiscard" @discard="confirmDiscard" />
</template>

<style scoped>
.source { white-space: pre-wrap; }
</style>
