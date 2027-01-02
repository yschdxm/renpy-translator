<script setup lang="ts">
import { tr } from '../i18n'
import { computed, ref } from 'vue'
import { NAlert, NButton, NCheckbox, NInput, NSelect } from 'naive-ui'
import NameHighlight from './NameHighlight.vue'
import {
  buildEditorHighlights,
  buildPreviewWithHighlights,
  type HighlightSegment,
  type ReverseSpan,
} from '../lib/nameHighlights'
import {
  initializePositions, isPending, makeManualPosition, needsOverride, needsRole,
  reviewPreview, textOccurrences,
  type NameReviewLink, type NameReviewPosition, type PositionDecision, type TextOccurrence,
} from '../lib/nameReviewPositions'

const props = defineProps<{
  original: string
  raw: string
  positions: NameReviewPosition[]
  existingLinks: NameReviewLink[]
  roles: { label: string; value: number }[]
  displayName: (id: number) => string
  disabled: boolean
  saving: boolean
  confirmed?: boolean
  focusSpan?: { start: number; end: number }
  reverseSpans?: ReverseSpan[]
  discoverySpans?: { start: number; end: number; text: string }[]
}>()
const emit = defineEmits<{ cancel: []; save: [positions: NameReviewPosition[], partialSave: boolean] }>()

const positions = ref(initializePositions(props.original, props.positions, props.existingLinks))
const addedIds = ref(new Set<string>())
const editedIds = ref(new Set<string>())
const activeId = ref((positions.value.find(isPending) || positions.value[0])?.occurrence_id ?? '')
const hoveredKeys = ref<string[] | null>(null)
const active = computed(() => positions.value.find(p => p.occurrence_id === activeId.value))
const remaining = computed(() => positions.value.filter(isPending).length)
const preview = computed(() => reviewPreview(props.original, props.raw, positions.value, props.displayName))
const editorHighlights = computed(() =>
  buildEditorHighlights(props.original, props.raw, positions.value, {
    reverseSpans: props.reverseSpans,
    editedIds: editedIds.value, confirmed: props.confirmed,
  }),
)
const previewHighlights = computed(() =>
  buildPreviewWithHighlights(props.original, props.raw, positions.value, props.displayName, {
    editedIds: editedIds.value, confirmed: props.confirmed,
  }),
)
const canSave = computed(() => !props.disabled && positions.value.length > 0 &&
  !preview.value.error && !preview.value.unconfirmedOverride)

const showAllRoles = ref(false)
const roleOptions = computed(() => {
  const p = active.value
  if (!p || showAllRoles.value || !p.candidates.length) return props.roles
  return props.roles.filter(role => p.candidates.includes(role.value) || role.value === p.id)
})
const decisions: Record<PositionDecision, string> = {
  pending: '待判断', bind: '关联人名', ordinary: '排除（普通词或其他含义）',
  omitted: '译文省略', pronoun: '译文使用代词', deferred: '暂不处理',
}
const origins: Record<string, string> = { rule: '规则匹配', manual: '人工决定', ai: 'AI 建议', legacy: '历史模板' }

const originalText = ref<HTMLElement>()
const targetText = ref<HTMLElement>()
const adding = ref(false)
const sourceQuery = ref('')
const sourceNumber = ref<number | null>(null)
const targetQuery = ref(active.value?.target || '')
const sourceMatches = computed(() => textOccurrences(props.original, sourceQuery.value))
const sourceMatch = computed(() => sourceMatches.value.find(match => match.n === sourceNumber.value))
const targetMatches = computed(() => textOccurrences(props.raw, targetQuery.value))
const addError = ref('')
const targetSelectionError = ref('')

function choose(p: NameReviewPosition) {
  activeId.value = p.occurrence_id
  targetQuery.value = p.target
  showAllRoles.value = false
  targetSelectionError.value = ''
}

function selectByHighlight(seg: HighlightSegment) {
  const keys = seg.pairKeys.length ? seg.pairKeys : (seg.id ? [seg.id] : [])
  if (!keys.length) return
  // If multiple source positions share one target span, cycle on repeated clicks.
  const currentIdx = keys.indexOf(activeId.value)
  const targetKey = currentIdx >= 0 && keys.length > 1
    ? keys[(currentIdx + 1) % keys.length]!
    : keys[0]!
  const match = positions.value.find(p => p.occurrence_id === targetKey)
  if (match) choose(match)
}

function markEdited(p: NameReviewPosition) {
  const next = new Set(editedIds.value)
  next.add(p.occurrence_id)
  editedIds.value = next
}

function setDecision(p: NameReviewPosition, decision: PositionDecision) {
  p.decision = decision
  delete p.override
  markEdited(p)
  if (!needsRole(decision)) p.id = 0
  if (decision !== 'bind') {
    p.target = targetQuery.value = ''
    p.target_n = 1
  }
  targetSelectionError.value = ''
}

function setRole(p: NameReviewPosition, id: number | null) {
  p.id = id ?? 0
  delete p.override
  markEdited(p)
}

function updateTarget(p: NameReviewPosition, query: string) {
  targetQuery.value = query
  targetSelectionError.value = ''
  const matches = textOccurrences(props.raw, query)
  setTarget(p, matches.length === 1 ? matches[0]!.n : null)
}

function setTarget(p: NameReviewPosition, n: number | null) {
  p.target = n ? targetQuery.value : ''
  p.target_n = n ?? 1
  delete p.override
  markEdited(p)
}

function changeSourceQuery(query: string) {
  sourceQuery.value = query
  sourceNumber.value = sourceMatches.value.length === 1 ? sourceMatches.value[0]!.n : null
  addError.value = ''
}

function selectedOccurrence(element: HTMLElement | undefined, text: string) {
  const selection = element?.ownerDocument.getSelection()
  if (!element || !selection?.rangeCount || selection.isCollapsed) return
  const range = selection.getRangeAt(0)
  if (!element.contains(range.startContainer) || !element.contains(range.endContainer)) return
  let fragment = range.toString()
  let start = 0
  if (fragment) {
    const prefix = range.cloneRange()
    prefix.selectNodeContents(element)
    prefix.setEnd(range.startContainer, range.startOffset)
    start = Array.from(prefix.toString()).length
  } else {
    // Some DOM implementations allow a Range on the highlight root's child offsets.
    // Treat those offsets as code-unit positions in the original text when possible.
    const rootOf = (node: Node) => node.nodeType === Node.ELEMENT_NODE
      ? ((node as Element).classList.contains('nh-root') ? node as Element : null)
      : node.parentElement?.closest<HTMLElement>('.nh-root') ?? null
    const startRoot = rootOf(range.startContainer)
    const endRoot = rootOf(range.endContainer)
    if (startRoot && startRoot === endRoot && element.contains(startRoot)
        && range.startOffset < range.endOffset) {
      const chars = Array.from(text)
      start = Array.from(text.slice(0, range.startOffset)).length
      const end = Math.min(chars.length, Array.from(text.slice(0, range.endOffset)).length)
      fragment = chars.slice(start, end).join('')
    }
  }
  const match = textOccurrences(text, fragment).find(m => m.start === start)
  if (match) return { fragment, match }
}

function pickSource() {
  const selected = selectedOccurrence(originalText.value, props.original)
  if (!selected) {
    addError.value = '请在原文中选中完整片段，或在下方查找片段。'
    return
  }
  sourceQuery.value = selected.fragment
  addPosition(selected.match)
}

function pickTarget(p: NameReviewPosition) {
  const selected = selectedOccurrence(targetText.value, props.raw)
  if (!selected) {
    targetSelectionError.value = '请在保存的译文中选中完整片段，或输入片段后选择位置。'
    return
  }
  targetSelectionError.value = ''
  targetQuery.value = selected.fragment
  setTarget(p, selected.match.n)
}

function addPosition(match: TextOccurrence) {
  const existing = positions.value.find(p => p.start === match.start && p.end === match.end)
  if (existing) {
    choose(existing)
    closeAdd()
    return
  }
  if (positions.value.some(p => p.start < match.end && match.start < p.end)) {
    addError.value = '选中的片段与已有位置重叠。请选择另一段文字。'
    return
  }
  const position = makeManualPosition(sourceQuery.value, match)
  addedIds.value.add(position.occurrence_id)
  positions.value.push(position)
  positions.value.sort((a, b) => a.start - b.start || a.end - b.end)
  choose(position)
  closeAdd()
}

// Only seed the current candidate's validated occurrences. Never infer
// another occurrence or bind to a role merely by opening the editor.
for (const span of [...(props.discoverySpans || [])].reverse()) {
  const match = textOccurrences(props.original, span.text)
    .find(m => m.start === span.start && m.end === span.end)
  if (!match || positions.value.some(p => p.start < match.end && match.start < p.end)) continue
  sourceQuery.value = span.text
  addPosition(match)
}
const focusSpan = props.focusSpan || props.discoverySpans?.[0]
if (focusSpan) {
  const focused = positions.value.find(p => p.start === focusSpan.start && p.end === focusSpan.end)
  if (focused) choose(focused)
}

function removeAdded(p: NameReviewPosition) {
  addedIds.value.delete(p.occurrence_id)
  positions.value = positions.value.filter(position => position !== p)
  const next = positions.value.find(isPending) || positions.value[0]
  if (next) choose(next)
  else activeId.value = ''
}

function closeAdd() {
  adding.value = false
  changeSourceQuery('')
}

function matchLabel(text: string, match: TextOccurrence) {
  const chars = Array.from(text)
  const before = chars.slice(Math.max(0, match.start - 10), match.start).join('')
  const fragment = chars.slice(match.start, match.end).join('')
  const after = chars.slice(match.end, match.end + 10).join('')
  return `${tr('第 ')}${match.n}${tr(' 处 · ')}${before}【${fragment}】${after}`
}

function save(partialSave: boolean) {
  if (!canSave.value || (!partialSave && remaining.value)) return
  emit('save', positions.value.map(p => ({ ...p, candidates: [...p.candidates] })), partialSave)
}
</script>

<template>
  <section class="position-editor" :aria-label="tr('按位置审查人名')">
    <div class="position-text">
      <div class="caption">{{ tr('原文') }}</div>
      <p ref="originalText" dir="auto"><NameHighlight
        :text="original"
        :spans="editorHighlights.source"
        :selected-key="activeId"
        :hovered-key="hoveredKeys"
        :disabled="disabled"
        interactive
        @select="selectByHighlight"
        @hover="hoveredKeys = $event"
      /></p>
      <template v-if="raw">
        <div class="caption">{{ tr('保存的译文') }}</div>
        <p ref="targetText" dir="auto"><NameHighlight
          :text="raw"
          :spans="editorHighlights.target"
          :selected-key="activeId"
          :hovered-key="hoveredKeys"
          :disabled="disabled"
          interactive
          @select="selectByHighlight"
          @hover="hoveredKeys = $event"
        /></p>
      </template>
    </div>
    <div class="position-toolbar">
      <span role="status">{{ tr('已处理') }} {{ positions.length - remaining }} / {{ positions.length }} {{ tr('处') }}</span>
      <n-button size="small" dashed :disabled="disabled" @click="adding = !adding">{{ tr('手动补位置') }}</n-button>
    </div>
    <div v-if="adding" class="position-card">
      <n-button size="small" :disabled="disabled" @mousedown.prevent @click="pickSource">{{ tr('添加原文选区') }}</n-button>
      <label>
        <span>{{ tr('查找原文片段') }}</span>
        <n-input :value="sourceQuery" :disabled="disabled" @update:value="changeSourceQuery" />
      </label>
      <label v-if="sourceMatches.length">
        <span>{{ tr('原文位置') }}</span>
        <select v-model="sourceNumber" :disabled="disabled">
          <option :value="null" disabled>{{ tr('请选择具体位置') }}</option>
          <option v-for="match in sourceMatches" :key="match.n" :value="match.n">{{ matchLabel(original, match) }}</option>
        </select>
      </label>
      <div v-else-if="sourceQuery" role="status">{{ tr('原文中没有完全相同的片段。') }}</div>
      <n-alert v-if="addError" type="warning">{{ addError }}</n-alert>
      <n-button size="small" :disabled="disabled || !sourceMatch" @click="sourceMatch && addPosition(sourceMatch)">{{ tr('添加所选位置') }}</n-button>
    </div>
    <ul v-if="positions.length" class="positions" :aria-label="tr('人名位置')">
      <li v-for="p in positions" :key="p.occurrence_id">
        <button type="button" :disabled="disabled" :aria-pressed="activeId === p.occurrence_id" @click="choose(p)">
          <strong>{{ p.source }} {{ tr('· 第') }} {{ p.source_n }} {{ tr('处') }}</strong>
          <span>{{ decisions[p.decision] }}<template v-if="needsRole(p.decision) && p.id && displayName(p.id)"> · {{ displayName(p.id) }}</template></span>
          <span v-if="p.decision === 'bind' && p.target">{{ tr('译文「') }}{{ p.target }}{{ tr('」第') }} {{ p.target_n }} {{ tr('处') }}</span>
        </button>
      </li>
    </ul>
    <div v-if="active" :key="active.occurrence_id" class="position-card">
      <div class="position-toolbar">
        <strong>{{ active.source }} {{ tr('· 第') }} {{ active.source_n }} {{ tr('处') }}</strong>
        <n-button v-if="addedIds.has(active.occurrence_id)" size="small" :disabled="disabled"
          @click="removeAdded(active)">{{ tr('移除新增位置') }}</n-button>
        <n-button v-else size="small" :disabled="disabled || active.decision === 'pending'"
          @click="setDecision(active, 'pending')">{{ tr('重置此处为待判断') }}</n-button>
      </div>
      <span>
        {{ origins[active.origin] }}
        <template v-if="active.evidence && active.evidence !== active.origin">{{ tr('（依据') }}{{ origins[active.evidence] }}）</template>
        <template v-if="active.reason"> · {{ active.reason }}</template>
      </span>
      <label>
        <span>{{ tr('处理方式') }}</span>
        <select :value="active.decision" :disabled="disabled"
          @change="setDecision(active, ($event.target as HTMLSelectElement).value as PositionDecision)">
          <option v-for="(label, decision) in decisions" :key="decision" :value="decision"
            :disabled="!raw && (decision === 'omitted' || decision === 'pronoun')">{{ label }}</option>
        </select>
      </label>
      <template v-if="needsRole(active.decision)">
        <n-select :value="active.id || null" :options="roleOptions" :disabled="disabled" filterable clearable
          :placeholder="tr('选择对应角色')" :input-props="{ 'aria-label': tr('对应角色') }" @update:value="id => active && setRole(active, id)" />
        <n-checkbox v-if="active.candidates.length" v-model:checked="showAllRoles" :disabled="disabled">{{ tr('显示全部角色') }}</n-checkbox>
        <template v-if="raw && (active.decision === 'bind' || active.decision === 'pronoun')">
          <n-button size="small" :disabled="disabled" @mousedown.prevent @click="pickTarget(active)">{{ tr('使用译文选区') }}</n-button>
          <label>
            <span>{{ active.decision === 'pronoun' ? tr('代词片段（可选，不随角色改名）') : tr('译文片段') }}</span>
            <n-input :value="targetQuery" :disabled="disabled" @update:value="value => active && updateTarget(active, value)" />
          </label>
          <label v-if="targetMatches.length">
            <span>{{ tr('译文位置') }}</span>
            <select :value="active.target ? active.target_n : ''" :disabled="disabled"
              @change="setTarget(active, Number(($event.target as HTMLSelectElement).value) || null)">
              <option value="">{{ tr('请选择具体位置') }}</option>
              <option v-for="match in targetMatches" :key="match.n" :value="match.n">{{ matchLabel(raw, match) }}</option>
            </select>
          </label>
          <div v-else-if="targetQuery" role="status">{{ tr('译文中没有完全相同的片段。') }}</div>
          <n-alert v-if="targetSelectionError" type="warning">{{ targetSelectionError }}</n-alert>
        </template>
      </template>
    </div>
    <div v-if="positions.length" class="position-text">
      <div class="caption">{{ tr('原文关联预览') }}</div>
      <p dir="auto"><NameHighlight
        v-if="previewHighlights.sourceText !== null"
        :text="previewHighlights.sourceText"
        :spans="previewHighlights.sourceSpans"
        :selected-key="activeId"
        :hovered-key="hoveredKeys"
        :disabled="disabled"
        interactive
        @select="selectByHighlight"
        @hover="hoveredKeys = $event"
      /><template v-else>{{ tr('原文片段重叠') }}</template></p>
      <template v-if="raw">
        <div class="caption">{{ tr('译文关联预览') }}</div>
        <p dir="auto"><NameHighlight
          v-if="previewHighlights.targetText !== null"
          :text="previewHighlights.targetText"
          :spans="previewHighlights.targetSpans"
          :selected-key="activeId"
          :hovered-key="hoveredKeys"
          :disabled="disabled"
          interactive
          @select="selectByHighlight"
          @hover="hoveredKeys = $event"
        /><template v-else>{{ tr('译文片段重叠') }}</template></p>
      </template>
    </div>
    <n-alert v-if="preview.error" type="warning">{{ preview.error }}</n-alert>
    <n-alert v-if="active && needsOverride(active)" type="warning">
      <div>{{ active.occurrence_id.startsWith('manual:') ? tr('此处位于规则识别范围之外。')
        : active.excluded ? tr('此处已被规则排除。') : tr('所选角色在此处的候选范围之外。') }}</div>
      <n-checkbox :checked="!!active.override" :disabled="disabled || !!preview.error"
        @update:checked="checked => { if (active) { active.override = checked; markEdited(active) } }">{{ tr('已核对预览，确认覆盖此处判断') }}</n-checkbox>
    </n-alert>
    <div v-else-if="preview.unconfirmedOverride" role="status">{{ tr('还有位置需要确认覆盖。') }}</div>
    <div class="position-actions">
      <n-button :disabled="saving" @click="emit('cancel')">{{ tr('取消') }}</n-button>
      <n-button :disabled="!canSave" :loading="saving" @click="save(true)">{{ tr('保存进度') }}</n-button>
      <n-button type="primary" :disabled="!canSave || !!remaining" :loading="saving" @click="save(false)">{{ tr('确认本句') }}</n-button>
    </div>
  </section>
</template>

<style scoped>
.position-editor, .position-card { display: grid; gap: 12px; margin-block: 14px; }
.position-card, .position-text { padding: 12px; border: 1px solid var(--rt-border); border-radius: 8px; }
.position-card > *, .position-card label { min-width: 0; }
.position-card label { display: grid; gap: 4px; }
.position-card select { max-width: 100%; font: inherit; color: inherit; background: var(--rt-inputBg); border: 1px solid var(--rt-border); border-radius: 4px; padding: 5px 8px; }
.position-text p { margin: 4px 0 10px; white-space: pre-wrap; overflow-wrap: anywhere; }
.position-text p:last-child { margin-bottom: 0; }
.caption { color: var(--rt-text3); font-size: 13px; }
.marked-position, .positions button { font: inherit; color: inherit; background: var(--rt-surfaceActive); border: 1px solid var(--rt-border); border-radius: 4px; cursor: pointer; }
.marked-position { user-select: text; padding: 0 2px; white-space: pre-wrap; }
.marked-position[data-decision="ordinary"] { color: var(--rt-text3); }
.marked-position[aria-pressed="true"], .positions button[aria-pressed="true"] { outline: 2px solid currentColor; outline-offset: -1px; }
.position-toolbar, .position-actions { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
.position-actions { justify-content: flex-end; }
.positions { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 8px; }
.positions button { display: grid; text-align: start; padding: 4px 8px; overflow-wrap: anywhere; max-width: 100%; }
.positions button span { font-size: 12px; }
</style>
