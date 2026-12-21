import { expect, it, vi } from 'vitest'
import { useInlineEdit } from '../src/composables/useInlineEdit'

it('行内编辑只提交实际修改，Enter 后失焦、切换行与取消不会重复或串行写入', async () => {
  const a = { id: 1, value: '北' }
  const b = { id: 2, value: '南' }
  const save = vi.fn(async () => {})
  const editor = useInlineEdit<typeof a>(row => row.id, row => row.value, save)
  editor.startEdit(a)
  await editor.commitEdit(a)
  expect(editor.isEditing(a)).toBe(false)
  editor.startEdit(a)
  editor.editingText.value = '北方'
  editor.startEdit(b)
  await editor.commitEdit(a)
  expect(editor.isEditing(b)).toBe(true)
  expect(editor.editingText.value).toBe('南')
  editor.editingText.value = '南方'
  editor.cancelEdit()
  await editor.commitEdit(b)
  expect(save).not.toHaveBeenCalled()
  editor.startEdit(a)
  editor.editingText.value = '北方'
  await Promise.all([editor.commitEdit(a), editor.commitEdit(a)])
  expect(save).toHaveBeenCalledExactlyOnceWith(a, '北方')
})
