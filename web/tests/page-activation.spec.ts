import { describe, expect, it } from 'vitest'
import { createApp, defineComponent, h, KeepAlive, nextTick, ref, watch } from 'vue'
import { usePageActivation } from '../src/composables/pageActivation'

/**
 * 模拟外壳：keep-alive + 按 key 换实例。页面里有一个受激活状态守卫的
 * 路由参数监听和一个"弹窗"标记，用来验证缓存实例不响应、停用时关弹窗。
 */
function mountShell() {
  const query = ref<string | undefined>(undefined)
  const key = ref('a')
  const events: string[] = []

  const Page = defineComponent({
    props: { id: { type: String, required: true } },
    setup(props) {
      const open = ref(false)
      const { isActive } = usePageActivation(() => {
        if (open.value) events.push(`close:${props.id}`)
        open.value = false
      })
      watch(query, (v) => {
        if (!isActive.value) return
        if (v === 'create') {
          open.value = true
          events.push(`open:${props.id}`)
        }
      }, { immediate: true })
      return () => h('div', open.value ? 'open' : 'closed')
    },
  })

  const Shell = defineComponent({
    setup() {
      return () => h(KeepAlive, null, {
        default: () => h(Page, { id: key.value, key: key.value }),
      })
    },
  })

  const el = document.createElement('div')
  document.body.appendChild(el)
  const app = createApp(Shell)
  app.mount(el)
  return { query, key, events, destroy: () => { app.unmount(); el.remove() } }
}

describe('keep-alive 页面的激活守卫', () => {
  it('激活时响应路由参数', async () => {
    const s = mountShell()
    s.query.value = 'create'
    await nextTick()

    expect(s.events).toEqual(['open:a'])
    s.destroy()
  })

  it('停用时关闭弹窗，缓存实例不再响应路由参数', async () => {
    const s = mountShell()
    s.query.value = 'create'
    await nextTick()
    s.key.value = 'b'   // 换实例：a 进缓存
    await nextTick()
    s.query.value = undefined
    await nextTick()
    s.query.value = 'create'
    await nextTick()

    // a 只在激活时响应过一次；之后只有新实例 b 响应
    expect(s.events.filter((e) => e === 'open:a')).toHaveLength(1)
    expect(s.events).toContain('close:a')
    expect(s.events[s.events.length - 1]).toBe('open:b')
    s.destroy()
  })
})
