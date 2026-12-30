import { expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import TranslationCandidates from '../src/components/TranslationCandidates.vue'

const names = { target_name:'简体中文', target_layer:'chinese', translation_choice:'create' }
const variant = { id:'a', folder:'zh_TW', layer:'tchinese', kind:'variant',
  total:42, translated:null, preview:['<em>例文</em>', '第二行'], selected:true }
const unknown = { ...variant, id:'b', folder:'extras', layer:'custom', kind:'unknown',
  translated:0, preview:[] }

it('地区与未知译本即使带预选标志也要手动勾选，预览只展示文本且不改变选择', async () => {
  const wrapper = mount(TranslationCandidates, { props: {
    payload: { ...names, candidates:[variant,unknown], can_delete:false }, disabled:false,
  } })
  const checks = wrapper.findAll<HTMLInputElement>('input[type=checkbox]')
  expect(checks.map(c => c.element.checked)).toEqual([false,false])
  expect(wrapper.text()).toContain('勾选即确认该译本适用于目标语言')
  expect(wrapper.text()).toContain('地区变体')
  expect(wrapper.text()).toContain('未识别的语言')
  expect(wrapper.text()).toContain('没有可预览的译文')
  expect(wrapper.text()).not.toContain('删除全部目标译本')
  const rows = wrapper.findAll('li')
  expect(rows[0].text()).toContain('未知')
  expect(rows[0].text()).toContain('42')
  expect(rows[1].text()).toContain('0')
  expect(checks[0].element.labels?.[0].textContent).toContain('zh_TW')
  const preview = wrapper.get('details')
  expect(preview.attributes('open')).toBeUndefined()
  await preview.get('summary').trigger('click')
  expect(preview.element.open).toBe(true)
  expect(preview.text()).toContain('<em>例文</em>')
  expect(preview.text()).toContain('第二行')
  expect(preview.find('em').exists()).toBe(false)
  const keep = wrapper.findAll('button').find(b => b.text() === '导入所选译文')!
  expect(keep.element.disabled).toBe(true)
  await checks[1].setValue(true)
  await checks[0].setValue(true)
  await checks[1].setValue(false)
  await keep.trigger('click')
  expect(wrapper.emitted('answer')).toEqual([[{action:'keep',selected:['a']}]])
  expect(unknown.selected).toBe(true)
})

it('历史问题省略预览时仍可选择并导入', async () => {
  const row = { id:'saved', folder:'custom', layer:'zh', kind:'unknown',
    total:12, translated:null, selected:false }
  const wrapper = mount(TranslationCandidates, { props:{
    payload:{ ...names, candidates:[row], can_delete:false }, disabled:false,
  } })
  expect(wrapper.find('details').exists()).toBe(false)
  expect(wrapper.text()).toContain('没有可预览的译文')
  expect(wrapper.text()).not.toContain('请先预览')
  expect(wrapper.text()).toContain('勾选即确认该译本适用于目标语言')
  await wrapper.get('input').setValue(true)
  await wrapper.findAll('button').find(b => b.text() === '导入所选译文')!.trigger('click')
  expect(wrapper.emitted('answer')).toEqual([[{action:'keep',selected:['saved']}]])
})

it('展开时把预览滚入可见范围，收起时不滚动', async () => {
  const wrapper = mount(TranslationCandidates, { props:{
    payload:{ ...names, candidates:[variant] }, disabled:false,
  } })
  const details = wrapper.get('details')
  const scroll = vi.fn()
  details.element.scrollIntoView = scroll
  await details.get('summary').trigger('click')
  await details.trigger('toggle')
  expect(scroll).toHaveBeenCalledWith({ block:'nearest' })
  scroll.mockClear()
  await details.get('summary').trigger('click')
  await details.trigger('toggle')
  expect(scroll).not.toHaveBeenCalled()
})

it('更新时只预选同时记住且选中的非匹配译本，允许取消勾选', async () => {
  const candidates = [
    { ...variant, remembered:true },
    { ...unknown, remembered:true },
    { ...unknown, id:'c', remembered:true, selected:false },
    { ...variant, id:'d', remembered:false },
  ]
  const wrapper = mount(TranslationCandidates, { props: {
    payload: { ...names, translation_choice:'update', candidates, can_delete:false }, disabled:false,
  } })
  const checks = wrapper.findAll<HTMLInputElement>('input[type=checkbox]')
  expect(checks.map(c => c.element.checked)).toEqual([true,true,false,false])
  await checks[0].setValue(false)
  await wrapper.findAll('button').find(b => b.text() === '导入所选译文')!.trigger('click')
  expect(wrapper.emitted('answer')).toEqual([[{action:'keep',selected:['b']}]])
})

it('无候选时禁止提交空列表，只有布尔权限才允许删除', async () => {
  const wrapper = mount(TranslationCandidates, { props: {
    payload: { ...names, candidates:[], can_delete:'true' }, disabled:false,
  } })
  expect(wrapper.text()).not.toContain('删除全部目标译本')
  await wrapper.setProps({ payload:{ ...names, candidates:[], can_delete:true } })
  expect(wrapper.findAll('button').find(b => b.text() === '删除全部目标译本并重新翻译')!.element.disabled).toBe(true)
  const buttons = wrapper.findAll('button')
  expect(buttons.find(b => b.text() === '导入所选译文')!.element.disabled).toBe(true)
  await buttons.find(b => b.text() === '跳过导入')!.trigger('click')
  expect(wrapper.emitted('answer')).toEqual([[{action:'skip'}]])
})

it('按语言标识区分同目录的译本，重新收到同一问题时不覆盖用户选择', async () => {
  const candidates = [{ ...variant, kind:'exact', layer:'chinese' },
    { ...unknown, folder:variant.folder, kind:'alias', layer:'zh_Hans' }]
  const payload = { ...names, candidates, can_delete:false }
  const wrapper = mount(TranslationCandidates, { props:{payload,disabled:false} })
  expect(wrapper.text()).not.toContain('跳过导入')
  expect(wrapper.text()).not.toContain('删除全部目标译本')
  expect(wrapper.text()).toContain('与目标语言一致')
  expect(wrapper.text()).toContain('同一语言的别名')
  const checks = wrapper.findAll<HTMLInputElement>('input[type=checkbox]')
  expect(checks[1].element.labels?.[0].textContent).toContain('zh_Hans')
  await checks[0].setValue(false)
  await wrapper.setProps({payload:structuredClone(payload)})
  expect(checks.map(c => c.element.checked)).toEqual([false,true])
  await wrapper.findAll('button').find(b => b.text() === '导入所选译文')!.trigger('click')
  expect(wrapper.emitted('answer')).toEqual([[{action:'keep',selected:['b']}]])
})
