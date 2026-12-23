<script setup lang="ts">
import { tr } from '../i18n'
/** 支持开发：爱发电嵌入卡片 + 支付宝/微信收款码（内容与 README「支持开发」同源）
 *
 * 爱发电嵌入用的是官方「前端嵌入」方案（ifdian.net/p/010ff078177211eca44f52540025c377）：
 *   <iframe src="https://afdian.com/leaflet?slug=yschdxm" width="640" height="200" scrolling="no">
 * slug 是创作者个人主页后缀（本项目为 yschdxm）。官方示例高度 200 会裁掉卡片底部，
 * 这里按实际内容高度取 232。卡片整块盖了一层透明按钮：点击一律走 openUrl 在系统
 * 浏览器打开爱发电主页——WebView2 里 iframe 内的 window.open 不可靠，离线时也不至于
 * 点进一个空框架。嵌入内容需要联网，离线时只显示按钮与说明。
 *
 * 安全：这是第三方页面，跑在带 pywebview 原生桥的 WebView 里。iframe 加了
 * sandbox="allow-scripts allow-same-origin"（不给 allow-top-navigation / allow-popups），
 * 它无法把顶层窗口导航到自己，也就拿不到桥接口；run.py 侧另外收紧了桥本身
 * （open_url 只放行 http(s)、open_folder 只打开已存在的目录）。
 */
import { onMounted, onUnmounted, ref } from 'vue'
import { NButton, NCard, NIcon, NText } from 'naive-ui'
import { HeartOutline, OpenOutline } from '@vicons/ionicons5'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import { openUrl } from '../api/native'
import alipayQr from '../../../.github/assets/alipay.png?url'
import wechatQr from '../../../.github/assets/wechat-pay.png?url'

const AFDIAN_URL = 'https://ifdian.net/a/yschdxm'
const LEAFLET_URL = 'https://afdian.com/leaflet?slug=yschdxm'

const online = ref(typeof navigator !== 'undefined' ? navigator.onLine : true)
const onOnline = () => { online.value = true }
const onOffline = () => { online.value = false }
onMounted(() => {
  window.addEventListener('online', onOnline)
  window.addEventListener('offline', onOffline)
})
onUnmounted(() => {
  window.removeEventListener('online', onOnline)
  window.removeEventListener('offline', onOffline)
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('支持开发')" :subtitle="tr('本工具完全免费、开源')" />
        </template>
      </page-toolbar>
    </template>

    <div class="page-narrow sponsor">
      <n-card size="small" :title="tr('请作者喝杯奶茶')">
        <n-text depth="2">
          {{ tr('本工具完全免费、开源。如果它为你的汉化工作节省了时间，欢迎通过下面任意一种方式请作者喝杯咖啡—— 你的每一份支持都会化作后续的功能更新与问题修复。') }}
        </n-text>
      </n-card>

      <n-card size="small" :title="tr('爱发电')">
        <n-text depth="3" class="rt-fs12">
          {{ tr('在爱发电支持可以留下你想看的功能需求。') }}
        </n-text>
        <div v-if="online" class="leaflet">
          <!-- 第三方页面跑在特权 WebView（pywebview 桥）里，必须加 sandbox：
               只给脚本与自身同源，不给 allow-top-navigation / allow-popups / allow-forms——
               卡片是纯展示，点击由下面的透明按钮统一走 openUrl。否则第三方页面一旦
               把顶层窗口导航到它自己，就能在顶层拿到 window.pywebview 桥接口。 -->
          <iframe :src="LEAFLET_URL" class="leaflet__frame" width="640" height="232"
                  scrolling="no" frameborder="0" :title="tr('爱发电')"
                  sandbox="allow-scripts allow-same-origin" referrerpolicy="no-referrer" />
          <button class="leaflet__overlay" :aria-label="`${tr('在浏览器中打开 ')}${AFDIAN_URL}`"
                  :title="tr('在浏览器中打开爱发电主页')" @click="openUrl(AFDIAN_URL)" />
        </div>
        <n-text v-else depth="3" class="rt-fs12">
          {{ tr('当前处于离线状态，爱发电卡片需要联网才能显示；可以直接扫码，或联网后点击下方按钮。') }}
        </n-text>
        <n-button type="primary" @click="openUrl(AFDIAN_URL)">
          <template #icon><n-icon><heart-outline /></n-icon></template>
          {{ tr('在爱发电支持我') }}<n-icon style="margin-left: 6px"><open-outline /></n-icon>
        </n-button>
      </n-card>

      <div class="qr-grid">
        <n-card size="small" :title="tr('支付宝')">
          <img :src="alipayQr" class="qr" :alt="tr('支付宝收款码')" />
        </n-card>
        <n-card size="small" :title="tr('微信支付')">
          <img :src="wechatQr" class="qr" :alt="tr('微信支付收款码')" />
        </n-card>
      </div>
    </div>
  </page-shell>
</template>

<style scoped>
.sponsor {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-4);
}
/* 爱发电卡片：官方嵌入页固定 640 宽；整块盖透明按钮，统一点击行为 */
.leaflet {
  position: relative;
  width: 100%;
  max-width: 640px;
  margin: var(--rt-space-3) 0;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-lg);
  overflow: hidden;
  background: #ffffff;
}
.leaflet__frame {
  display: block;
  width: 100%;
  height: 232px;
  border: 0;
}
.leaflet__overlay {
  position: absolute;
  inset: 0;
  border: 0;
  padding: 0;
  background: transparent;
  cursor: pointer;
}
.qr-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--rt-space-4);
}
@media (max-width: 720px) {
  .qr-grid { grid-template-columns: minmax(0, 1fr); }
}
.qr {
  display: block;
  width: 100%;
  max-width: 240px;
  height: auto;
  margin: 0 auto;
  border-radius: var(--rt-radius-md);
}
</style>
