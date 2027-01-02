import { onActivated, ref, watch, type Ref } from 'vue'
import { readDraft, writeDraft } from '../lib/workspaceDraft'

/** One scoped resource per review type. Only an explicit discard or the
 * removal of the last edit may clear it, never teardown of the editor. */
export function useReviewDraft<T>(resource: () => string, rows: Ref<T[]>,
                                  edited: (row: T) => boolean, snapshot: (row: T) => T) {
  const read = () => readDraft<T[]>(resource()) ?? []
  const pending = ref(!!read().length)
  let attached = false
  onActivated(() => { pending.value = !!read().length })
  watch(() => rows.value.filter(edited).map(snapshot), edits => {
    if (!attached || (!edits.length && !pending.value)) return
    pending.value = !!edits.length
    writeDraft(resource(), pending.value ? edits : null, pending.value)
  }, { flush: 'sync' })

  function previous() {
    const edits = attached ? rows.value.filter(edited) : read()
    pending.value = !!edits.length
    attached = true
    return edits
  }
  function detach() {
    attached = false
    rows.value = []
    pending.value = !!read().length
  }
  function discard() {
    if (pending.value) writeDraft(resource(), null, false)
    detach()
  }
  return { previous, detach, discard, pending }
}
