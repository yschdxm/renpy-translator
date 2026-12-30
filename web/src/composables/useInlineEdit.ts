/** 行内编辑。工作区恢复时核对行身份、原值和版本，提交失败或取消同名组确认保留输入。 */
import { computed, onBeforeUnmount, onDeactivated, ref, watch } from 'vue'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import { projectId } from '../workspace'

interface InlineDraft {
  key: string | number
  label: string
  revision: string
  original: string
  text: string
}

interface WorkspaceEdit<Row> {
  resource: string
  rows: () => Row[]
  submit: (row: Row) => Promise<void>
  revision: (row: Row) => string
  label: (row: Row) => string
}

export function useInlineEdit<Row>(
  rowKey: (row: Row) => string | number,
  getValue: (row: Row) => string,
  save: (row: Row, value: string) => Promise<void | false>,
  options?: WorkspaceEdit<Row>,
) {
  const storage = projectId ? options : undefined
  const restored = storage && readDraft<InlineDraft | null>(storage.resource)
  const base = ref<InlineDraft | null>(restored ?? null)
  const editingKey = computed(() => base.value?.key ?? null)
  const editingText = ref(restored?.text ?? '')
  const committing = ref(false)
  const dirty = computed(() => !!storage && !!base.value && editingText.value !== base.value.original)
  let epoch = 0
  let restoredInput = !!restored
  let nextKey: string | number | undefined

  if (storage) {
    watch([base, editingText], () => {
      restoredInput = false
      const draft = base.value && { ...base.value, text: editingText.value }
      writeDraft(storage.resource, draft, dirty.value)
    }, { flush: 'sync' })
    function pause() {
      epoch++
      nextKey = undefined
      committing.value = false
    }
    onBeforeUnmount(pause)
    onDeactivated(pause)
  }

  function isEditing(row: Row): boolean {
    return editingKey.value === rowKey(row) && (!storage ||
      (base.value?.revision === storage.revision(row) && base.value.original === getValue(row)))
  }

  function startEdit(row: Row): void {
    if (storage && (committing.value || dirty.value)) {
      // A cell click, unlike blur, identifies an explicit destination. Reload
      // the target by key after save, since the list and its values may change.
      if (rowKey(row) === editingKey.value) return
      const current = storage.rows().find(isEditing)
      if (!current && !committing.value) return
      nextKey = rowKey(row)
      if (current && !committing.value) void storage.submit(current)
      return
    }
    if (committing.value || dirty.value) return
    const text = getValue(row)
    base.value = { key: rowKey(row), original: text, text,
      label: storage?.label(row) ?? '', revision: storage?.revision(row) ?? '' }
    editingText.value = text
  }

  /** 工作区只在同一编辑实例明确保存成功时清理草稿。 */
  async function commitEdit(row: Row): Promise<void> {
    if (committing.value || !isEditing(row)) return
    const submitted = editingText.value
    if (submitted === getValue(row)) return cancelEdit()
    if (!storage) {
      cancelEdit()
      await save(row, submitted)
      return
    }
    const version = ++epoch
    committing.value = true
    try {
      const saved = await save(row, submitted)
      if (version === epoch && saved !== false && submitted === editingText.value) {
        const target = nextKey === undefined ? undefined : storage.rows().find(r => rowKey(r) === nextKey)
        cancelEdit()
        if (target) startEdit(target)
      }
    } finally {
      if (version === epoch) {
        nextKey = undefined
        committing.value = false
      }
    }
  }

  function cancelEdit(): void {
    epoch++
    nextKey = undefined
    committing.value = false
    base.value = null
    editingText.value = ''
  }

  // 窗口移交或焦点离开 iframe 也会触发 blur，不能把它当作用户提交。
  function shouldCommitBlur(event: FocusEvent): boolean {
    if (!storage) return true
    if (restoredInput) return false
    const next = event.relatedTarget
    return next instanceof Element && next.ownerDocument === document && !next.closest('.inline-draft')
  }

  return { editingKey, editingText, isEditing, startEdit, commitEdit, cancelEdit,
    committing, dirty, shouldCommitBlur, editingLabel: computed(() => base.value?.label ?? '') }
}
