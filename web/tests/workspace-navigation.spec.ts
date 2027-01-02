import { beforeEach, afterEach, expect, it, vi } from 'vitest'
import { createPinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h, ref } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { NMessageProvider, NSelect } from 'naive-ui'
import { beginNavigation, entryFor, followEntry } from '../src/lib/workspaceNavigation'
import { tr } from '../src/i18n'
import { api } from '../src/api/client'
import { useTranslationOptions } from '../src/composables/useTranslationOptions'
import TranslationPage from '../src/pages/TranslationPage.vue'
import type { ProjectItem } from '../src/stores/projects'

const link = (path: string) => entryFor(new URL(path, 'http://localhost'))
const host = { open: vi.fn(), home: vi.fn(), close: vi.fn() }
beforeEach(() => { vi.clearAllMocks() })
afterEach(() => { vi.restoreAllMocks() })

it('深链接以项目 ID 定位，拒绝会话和操作参数，保留查询与页码', async () => {
  const entry = link('/p/abc-1/strings?sid=x&search=found&page=2&action=translate&owner_epoch=10')
  expect(entry).toEqual({project:'abc-1',path:'/strings?page=2&search=found'})
  const items = [{name:'old', project_id:'other'}, {name:'renamed', project_id:'abc-1'}] as ProjectItem[]
  expect(await followEntry(host, async () => items,entry)).toBe(true)
  expect(host.open).toHaveBeenCalledWith('renamed',entry!.path,'abc-1',expect.any(Number))
  expect(host.home).not.toHaveBeenCalled()
  expect(link('/p/aaa')).toEqual({project:'aaa',path:'/overview'})
  expect(link('/p/aaa/jobs')?.path).toBe('/jobs')
  expect(link('/p/aaa/prompts')?.path).toBe('/prompts')
  expect(link('/p/aaa/models')).toBeUndefined()
  expect(link('/p/aaa/%2F%2Fexample.com')).toBeUndefined()
})

it('只为仍然有效的深链接失败返回主页并通知项目不可用', async () => {
  const missing = vi.fn()
  const entry = link('/p/abc/strings')
  const list = async () => [{name:'A',project_id:'abc'}] as ProjectItem[]
  window.addEventListener('rt:project-not-found',missing)
  try {
    host.open.mockImplementationOnce(async () => {
      beginNavigation()
      throw Error('obsolete')
    })
    expect(await followEntry(host,list,entry)).toBeUndefined()
    expect(host.home).not.toHaveBeenCalled()
    expect(missing).not.toHaveBeenCalled()
    host.open.mockRejectedValueOnce(Error('missing'))
    expect(await followEntry(host,list,entry)).toBe(false)
    expect(host.home).toHaveBeenCalledExactlyOnceWith('/projects')
    expect(missing).toHaveBeenCalledOnce()
  } finally {
    window.removeEventListener('rt:project-not-found',missing)
  }
})

it('无 ID 的旧地址和已失效的项目不会静默打开同名项目', async () => {
  const list = vi.fn().mockResolvedValue([{name:'abc', project_id:'other'}])
  await followEntry(host,list,link('/dialogue?search=x'))
  expect(list).not.toHaveBeenCalled()
  expect(host.home).toHaveBeenCalledWith('')
  expect(await followEntry(host,list,link('/p/abc/translation'))).toBe(false)
  expect(host.open).not.toHaveBeenCalled()
  expect(host.home).toHaveBeenLastCalledWith('/projects')
})

it('翻译页展示生效模型，选择时校验修订，冲突后重取；风格指南和用量进入所属页面', async () => {
  const binding = {binding:'', legacy:true, effective:'a', revision:5, models:[
    {id:'a',name:'Default',model:'alpha'},{id:'b',name:'Other',model:'beta'},
  ]}
  const router = createRouter({history:createMemoryHistory(),routes:[
    {path:'/:pathMatch(.*)*',component:TranslationPage},
  ]})
  await router.push('/translation')
  const get = vi.spyOn(api,'get').mockImplementation(async path => {
    if (path.endsWith('model-binding')) return {...binding}
    if (path.endsWith('translate-options')) return {preset:'light',revision:2,flags:{},context_lines:4}
    return {current_project:'project',has_translator:true}
  })
  const put = vi.spyOn(api,'put').mockImplementation(async (_path, request) => {
    Object.assign(binding,{legacy:false,revision:6,binding:'b',effective:'b'})
    expect(request).toEqual({binding:'b', expected_revision:5})
    return {...binding}
  })
  const wrapper = mount(defineComponent({
    setup: () => () => h(NMessageProvider, {}, {default: () => h(TranslationPage)}),
  }), {global:{plugins:[createPinia(),router]}})
  try {
    await flushPromises()
    expect(wrapper.text()).toContain('Default · alpha')
    const select = wrapper.findAllComponents(NSelect)[0]
    expect(select.props('value')).toBe('legacy')
    select.vm.$emit('update:value','b')
    select.vm.$emit('update:value','b')
    await flushPromises()
    expect(put).toHaveBeenCalledTimes(1)
    expect(put).toHaveBeenCalledWith('/api/current/model-binding', {binding:'b', expected_revision:5})
    expect(wrapper.text()).toContain('Other · beta')
    put.mockRejectedValueOnce(new Error('stale'))
    binding.revision = 7
    binding.effective = 'a'
    binding.binding = ''
    select.vm.$emit('update:value','')
    await flushPromises()
    expect(put).toHaveBeenCalledWith('/api/current/model-binding', {binding:'',expected_revision:6})
    expect(wrapper.text()).toContain('Default · alpha')
    get.mockClear()
    window.dispatchEvent(new Event('rt:model-changed'))
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/api/current/model-binding')
    const buttons = wrapper.findAll('button')
    for (const [label,path] of [['模型配置','/models'],['用量统计','/usage'],['风格指南','/dialogue'],['提示词设置','/prompts']]) {
      await buttons.find(b => b.text() === tr(label))!.trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.path).toBe(path)
      if (path === '/dialogue') expect(router.currentRoute.value.query.style).toBe('1')
    }
  } finally { wrapper.unmount() }
})

it('模式保存期间刷新不能用旧响应覆盖新修订，冲突后重新读取', async () => {
  const data = {preset:'deep', flags:{}, context_lines:2, revision:1}
  const get = vi.spyOn(api,'get').mockResolvedValue(data)
  let finish!: (result: unknown) => void
  const put = vi.spyOn(api,'put').mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
  let options!: ReturnType<typeof useTranslationOptions>
  const child = defineComponent({setup() { options = useTranslationOptions(ref(true)); return () => h('div') }})
  const wrapper = mount(() => h(NMessageProvider,null,{default:() => h(child)}))
  try {
    expect(options.savingOptions.value).toBe(true)
    await options.loadTranslateOptions()
    const save = options.applyPreset('light')
    const during = options.loadTranslateOptions()
    finish({...data,preset:'light',revision:2})
    await Promise.all([save,during])
    expect(options.translatePreset.value).toBe('light')
    get.mockResolvedValue({...data,preset:'bulk',revision:3})
    put.mockRejectedValueOnce(new Error('conflict'))
    await options.setContextLines(5)
    expect(put).toHaveBeenLastCalledWith('/api/current/translate-options',{expected_revision:2,context_lines:5})
    expect(options.translatePreset.value).toBe('bulk')
    expect(options.contextLines.value).toBe(2)
    put.mockResolvedValue({...data,preset:'light',revision:4})
    await options.applyPreset('light')
    expect(put).toHaveBeenLastCalledWith('/api/current/translate-options',{expected_revision:3,preset:'light'})
  } finally { wrapper.unmount() }
})
