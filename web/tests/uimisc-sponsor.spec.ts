import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NConfigProvider } from 'naive-ui'
import { h, nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import SponsorPage from '../src/pages/SponsorPage.vue'
import { openUrl } from '../src/api/native'

vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title', 'subtitle'], template: '<header>{{ title }}</header>' },
}))
vi.mock('../src/api/native', () => ({
  openUrl: vi.fn(),
}))
vi.mock('../../.github/assets/alipay.png?url', () => ({ default: '/mock/alipay.png' }))
vi.mock('../../.github/assets/wechat-pay.png?url', () => ({ default: '/mock/wechat-pay.png' }))

function setNavigatorOnline(value: boolean) {
  Object.defineProperty(window.navigator, 'onLine', {
    configurable: true,
    get: () => value,
  })
}

describe('SponsorPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    setNavigatorOnline(true)
  })

  afterEach(() => {
    setNavigatorOnline(true)
  })

  it('在线状态渲染受沙箱保护的爱发电卡片与收款码，点击覆盖层与按钮均通过原生桥打开主页', async () => {
    const wrapper = mount(() => h(NConfigProvider, null, () => h(SponsorPage)))
    try {
      const iframe = wrapper.get('iframe[title="爱发电"]')
      expect(iframe.attributes('src')).toBe('https://afdian.com/leaflet?slug=yschdxm')
      expect(iframe.attributes('sandbox')).toBe('allow-scripts allow-same-origin')
      expect(iframe.attributes('sandbox')).not.toContain('allow-top-navigation')
      expect(iframe.attributes('sandbox')).not.toContain('allow-popups')
      expect(iframe.attributes('referrerpolicy')).toBe('no-referrer')

      expect(wrapper.get('img[alt="支付宝收款码"]').exists()).toBe(true)
      expect(wrapper.get('img[alt="微信支付收款码"]').exists()).toBe(true)

      await wrapper.get('.leaflet__overlay').trigger('click')
      expect(openUrl).toHaveBeenCalledTimes(1)
      expect(openUrl).toHaveBeenLastCalledWith('https://ifdian.net/a/yschdxm')

      const btn = wrapper.findAll('button').find(b => b.text().includes('在爱发电支持我'))!
      await btn.trigger('click')
      expect(openUrl).toHaveBeenCalledTimes(2)
      expect(openUrl).toHaveBeenLastCalledWith('https://ifdian.net/a/yschdxm')
    } finally {
      wrapper.unmount()
    }
  })

  it('响应浏览器 offline / online 事件切换爱发电卡片与离线提示，并卸载监听', async () => {
    setNavigatorOnline(false)
    const wrapper = mount(() => h(NConfigProvider, null, () => h(SponsorPage)))
    try {
      expect(wrapper.find('iframe').exists()).toBe(false)
      expect(wrapper.text()).toContain('当前处于离线状态')

      window.dispatchEvent(new Event('online'))
      await nextTick()
      expect(wrapper.find('iframe[title="爱发电"]').exists()).toBe(true)
      expect(wrapper.text()).not.toContain('当前处于离线状态')

      window.dispatchEvent(new Event('offline'))
      await nextTick()
      expect(wrapper.find('iframe').exists()).toBe(false)
      expect(wrapper.text()).toContain('当前处于离线状态')

      // 离线仍可点击主按钮去打开网页
      const btn = wrapper.findAll('button').find(b => b.text().includes('在爱发电支持我'))!
      await btn.trigger('click')
      expect(openUrl).toHaveBeenCalledWith('https://ifdian.net/a/yschdxm')
    } finally {
      wrapper.unmount()
    }
  })
})
