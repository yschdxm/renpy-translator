import { afterEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, mount } from '@vue/test-utils'
import { defineComponent, h, KeepAlive, nextTick, onMounted, ref } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import PageShell from '../src/components/PageShell.vue'
import {
  activeScrollEl, clearPageScrollPositions, recordActiveScrollPosition, usePageScroll,
} from '../src/composables/usePageScroll'

// 多个用例都挂到 document.body：必须逐个卸载，否则文档里会留下上一个用例的
// .page-shell__body，activeScrollEl() 会取到别人的滚动容器
enableAutoUnmount(afterEach)

const env = vi.hoisted(() => ({projectId:''}))
vi.mock('../src/workspace', async original => ({
  ...await original<typeof import('../src/workspace')>(), get projectId(){ return env.projectId },
}))
afterEach(() => { env.projectId = ''; vi.restoreAllMocks() })

const router = createRouter({
  history: createWebHistory(),
  routes: [{ path: '/:pathMatch(.*)*', component: { render: () => null } }],
})

/** 与真实页面一致：每个页面组件自带 PageShell（切换页面 = 新的 body 滚动容器） */
function page(tag: string) {
  return defineComponent({
    setup() {
      usePageScroll()
      return () => h(PageShell, null, { default: () => h('div', tag) })
    },
  })
}
const PageA = page('A')
const PageB = page('B')

/** 模拟 AppInner：keep-alive 切页；epoch 变化 = 切项目（页面重挂载，不取回旧缓存） */
const Host = defineComponent({
  components: { PageA, PageB },
  setup() {
    const cur = ref<'A' | 'B'>('A')
    const epoch = ref(0)
    return { cur, epoch }
  },
  render() {
    return h(KeepAlive, null, {
      default: () => h(this.cur === 'A' ? PageA : PageB, { key: `${this.cur}-${this.epoch}` }),
    })
  },
})

async function mountHost() {
  // 必须挂到文档里：usePageScroll 按选择器在文档中找活动页的滚动容器
  const w = mount(Host, { global: { plugins: [router] }, attachTo: document.body })
  await router.isReady()
  await nextTick()
  const body = () => w.find('.page-shell__body').element as HTMLElement
  return { w, body }
}

async function switchTo(w: { vm: { cur: 'A' | 'B' } }, cur: 'A' | 'B') {
  w.vm.cur = cur
  await nextTick()
  await nextTick()
  // onActivated 里有 await nextTick()，微任务链要再让一次宏任务才跑完
  await new Promise((r) => setTimeout(r, 0))
}

describe('usePageScroll 滚动位置保留', () => {
  it('直接拆窗时 rtFlush 采集当前路由，重挂载后等列表加载再恢复',async () => {
    env.projectId = 'moved'
    clearPageScrollPositions()
    sessionStorage.clear()
    await router.push('/dialogue?filter=a')
    vi.doMock('../src/router', () => ({default:router}))
    vi.doMock('../src/App.vue', () => ({default:defineComponent({render:() => h('span')})}))
    const drafts = await import('../src/lib/workspaceDraft')
    vi.spyOn(drafts,'prepareDrafts').mockResolvedValue()
    const root = document.createElement('div')
    root.id = 'app'
    document.body.appendChild(root)
    try {
      await import('../src/main')
      await vi.waitFor(() => expect(window.rtFlush).toBeTypeOf('function'))
      const {body,w} = await mountHost()
      body().scrollTop = 673
      expect(window.rtFlush!()).toBe(false)
      const storageKey = 'rt.draft.moved.scroll'
      expect(JSON.parse(sessionStorage.getItem(storageKey)!).value).toEqual({'/dialogue':673})
      w.unmount()
      clearPageScrollPositions()
      let top = 0
      let ready = false
      const delayed = defineComponent({
        setup(){
          usePageScroll()
          onMounted(() => Object.defineProperty(activeScrollEl()!, 'scrollTop',{
            get:() => top,set:value => {top = ready ? value : 0},
          }))
          return () => h(PageShell)
        },
      })
      mount(() => h(KeepAlive,null,() => h(delayed)),{global:{plugins:[router]},attachTo:document.body})
      await nextTick()
      await nextTick()
      expect(top).toBe(0)
      window.rtFlush!()
      ready = true
      activeScrollEl()!.appendChild(document.createElement('table'))
      await nextTick()
      await nextTick()
      expect(top).toBe(673)
    } finally {
      root.remove()
      delete window.rtFlush
      delete window.rtPersist
      vi.doUnmock('../src/router')
      vi.doUnmock('../src/App.vue')
      sessionStorage.clear()
    }
  })
  it.each([true,false])('首次列表迟到后恢复被截断的位置，仅限仍在原页面 %s', async same => {
    clearPageScrollPositions()
    env.projectId = 'scroll-project'
    const anchor = document.createElement('div')
    anchor.className = 'page-shell__body'
    document.body.appendChild(anchor)
    anchor.scrollTop = 155
    await router.push('/a')
    recordActiveScrollPosition('/a')
    anchor.remove()
    let top = 0
    let ready = false
    const delayed = defineComponent({
      setup() {
        usePageScroll()
        onMounted(() => Object.defineProperty(activeScrollEl()!, 'scrollTop', {
          get: () => top, set: value => { top = ready ? value : 0 },
        }))
        return () => h(PageShell)
      },
    })
    mount(() => h(KeepAlive, null, () => h(delayed)), {global:{plugins:[router]},attachTo:document.body})
    const el = activeScrollEl()!
    await nextTick()
    if (!same) await router.push('/b')
    ready = true
    el.appendChild(document.createElement('table'))
    await nextTick()
    await nextTick()
    expect(el.scrollTop).toBe(same ? 155 : 0)
  })
  it('活动页的滚动容器就是文档里唯一的 .page-shell__body', async () => {
    clearPageScrollPositions()
    const { body } = await mountHost()
    expect(activeScrollEl()).toBe(body())
  })

  it('切走时记录、切回时恢复', async () => {
    clearPageScrollPositions()
    const { w, body } = await mountHost()
    body().scrollTop = 120

    recordActiveScrollPosition(router.currentRoute.value.path)  // 路由守卫里做的事
    await switchTo(w, 'B')
    expect(body().scrollTop).toBe(0)  // 新页面是新的滚动容器，从顶部开始

    // 模拟浏览器在摘出/放回时把 scrollTop 归零，确保恢复确实来自 usePageScroll
    body().scrollTop = 0
    await switchTo(w, 'A')
    expect(body().scrollTop).toBe(120)
  })

  it('记录的是当前可见页的位置（失活页的 DOM 已不在文档里）', async () => {
    clearPageScrollPositions()
    const { w, body } = await mountHost()
    await switchTo(w, 'B')
    body().scrollTop = 45
    recordActiveScrollPosition(router.currentRoute.value.path)
    await switchTo(w, 'A')
    expect(body().scrollTop).toBe(45)
  })

  it('切项目：位置清空且页面重挂载，新实例从顶部开始', async () => {
    clearPageScrollPositions()
    const { w, body } = await mountHost()
    body().scrollTop = 80
    recordActiveScrollPosition(router.currentRoute.value.path)
    clearPageScrollPositions()
    await switchTo(w, 'B')
    w.vm.epoch++  // 切项目：key 变化 → A 重挂载
    await switchTo(w, 'A')
    expect(body().scrollTop).toBe(0)
  })

  it('后台刷新后二次恢复（表格重绘不把位置顶走）', async () => {
    clearPageScrollPositions()
    let refreshes = 0
    const Refreshing = defineComponent({
      setup() {
        usePageScroll(async () => {
          refreshes++
          // 刷新期间容器被重绘：位置被顶回顶部
          const el = activeScrollEl()
          if (el) el.scrollTop = 0
        })
        return () => h(PageShell, null, { default: () => h('div', 'R') })
      },
    })
    const Host2 = defineComponent({
      components: { Refreshing, PageB },
      setup() {
        const cur = ref<'R' | 'B'>('R')
        return { cur }
      },
      render() {
        return h(KeepAlive, null, {
          default: () => h(this.cur === 'R' ? Refreshing : PageB, { key: this.cur }),
        })
      },
    })
    const w2 = mount(Host2, { global: { plugins: [router] }, attachTo: document.body })
    await router.isReady()
    await nextTick()
    activeScrollEl()!.scrollTop = 200
    recordActiveScrollPosition(router.currentRoute.value.path)

    await switchTo(w2, 'B')   // 首次挂载不触发刷新
    expect(refreshes).toBe(0)
    w2.vm.cur = 'R'            // 失活 → 激活：恢复 → 后台刷新 → 二次恢复
    await nextTick()
    await nextTick()
    await new Promise((r) => setTimeout(r, 0))
    expect(refreshes).toBe(1)
    expect(activeScrollEl()!.scrollTop).toBe(200)
  })
})
