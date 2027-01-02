import { pageSelection } from '../lib/pageSelection'
import { tr } from '../i18n'
import { computed, h, onActivated, onDeactivated, onMounted, onUnmounted, shallowRef } from 'vue'
import { NButton, NCheckbox, NDropdown, useMessage } from 'naive-ui'
import type { DataTableColumns, DropdownOption } from 'naive-ui'
import { ChevronDownOutline } from '@vicons/ionicons5'
import { renderIcon } from '../components/icons'
import { toastError, toastOk } from '../api/client'

/** 翻页只改变可见范围。筛选、手选和离开页面都会使在途的全选请求失效。 */
export function useTranslationSelection<Row extends { id: number | string }>(options: {
  pageRows: () => Row[]
  filteredIds: () => Row['id'][] | Promise<Row['id'][]>
  label?: (row: Row) => string
  disabled?: () => boolean
  selectable?: (row: Row) => boolean
  escapeBlocked: () => boolean
  unit: '条' | '人'
}) {
  const message = useMessage()
  const selectedIds = shallowRef<Row['id'][]>([])
  const locked = () => options.disabled?.() ?? false
  const selected = computed(() => new Set(selectedIds.value))
  const selectable = options.selectable ?? (() => true)
  const pageIds = computed(() => options.pageRows().filter(selectable).map(row => row.id))
  const page = computed(() => pageSelection(pageIds.value, id => selected.value.has(id)))
  let version = 0

  function beginSelection() {
    const current = ++version
    return () => current === version
  }

  function toggle(ids: Row['id'][], value: boolean) {
    if (locked()) return
    version++
    const next = new Set(selectedIds.value)
    for (const id of ids) {
      if (value) next.add(id)
      else next.delete(id)
    }
    selectedIds.value = [...next]
  }

  function resetSelection() {
    version++
    selectedIds.value = []
  }

  async function selectFiltered() {
    const current = beginSelection()
    try {
      const ids = await options.filteredIds()
      if (!current() || locked()) return
      selectedIds.value = ids
      toastOk(message, `${tr('已选中 ')}${ids.length} ${tr(options.unit)}${tr('（全部筛选结果，含未显示页）')}`)
    } catch (error) {
      if (current()) toastError(message, error)
    }
  }

  const menu = computed<DropdownOption[]>(() => [
    { key: 'page', label: page.value.checked ? tr('取消本页选择') : tr('本页全选'), disabled: locked() || !pageIds.value.length },
    { key: 'filtered', get label() { return tr('全选筛选结果') } },
    { key: 'divider', type: 'divider' },
    { key: 'clear', get label() { return tr('清除选择') } },
  ])
  function onSelect(key: string) {
    if (locked()) return
    if (key === 'page') toggle(pageIds.value, !page.value.checked)
    else if (key === 'filtered') void selectFiltered()
    else if (key === 'clear') resetSelection()
  }

  const selectionColumn: DataTableColumns<Row>[number] = {
    key: '_sel', width: 56, align: 'center',
    title: () => h('span', { style: 'display: inline-flex; align-items: center; gap: 2px' }, [
      h(NCheckbox, {
        checked: page.value.checked, indeterminate: page.value.partial, disabled: locked() || !pageIds.value.length,
        'aria-label': page.value.checked ? tr('取消本页选择') : tr('本页全选'),
        'onUpdate:checked': (value: boolean) => toggle(pageIds.value, value),
      }),
      h(NDropdown, { options: menu.value, disabled: locked(), onSelect }, () => h(NButton, {
        size: 'tiny', quaternary: true, style: 'padding: 0 2px',
        'aria-label': tr('全选筛选结果 / 清除'), renderIcon: renderIcon(ChevronDownOutline), get title() { return tr('全选筛选结果 / 清除') },
      })),
    ]),
    render: row => h(NCheckbox, {
      checked: selected.value.has(row.id), disabled: locked() || !selectable(row),
      'aria-label': options.label?.(row) ?? `${tr('选择第 ')}${row.id}${tr(' 项')}`,
      'onUpdate:checked': (value: boolean) => toggle([row.id], value),
    }),
  }

  function onKeydown(event: KeyboardEvent) {
    if (locked() || event.key !== 'Escape' || event.defaultPrevented || options.escapeBlocked()) return
    if (event.target instanceof Element && event.target.closest('[role="dialog"], .n-modal')) return
    resetSelection()
  }
  function activate() { window.addEventListener('keydown', onKeydown) }
  function deactivate() {
    version++
    window.removeEventListener('keydown', onKeydown)
  }
  onMounted(activate)
  onActivated(activate)
  onDeactivated(deactivate)
  onUnmounted(deactivate)
  return { selectedIds, selectionColumn, resetSelection, beginSelection }
}
