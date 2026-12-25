import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { readFileSync } from 'node:fs'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), {
    name: 'startup-messages',
    transformIndexHtml(html) {
      // 主脚本或语言包损坏时，重试页也要能独立显示。
      const data = readFileSync(new URL('../src/startup_messages.json', import.meta.url), 'utf8')
      return html.replace('/* startup-messages */ {}', () =>
        JSON.stringify(JSON.parse(data)).replaceAll('<', '\\u003c'))
    },
  }],
  build: {
    rollupOptions: {
      output: {
        // 大依赖独立分包：框架层与组件库分开缓存（router 已有 chunk 404 自动刷新兜底）。
        // rolldown 的 manualChunks 会递归吞并依赖，改用 advancedChunks + priority
        // 保证 vue 运行时归 vendor-vue 而不是被 naive-ui 组吸走。
        advancedChunks: {
          groups: [
            {
              name: 'vendor-vue',
              // vue 生态（含 @vue/* 运行时包；注意精确匹配包名段，避免误吞 vueuc）
              test: /[\\/]node_modules[\\/](?:@vue|vue|vue-router|pinia)[\\/]/,
              priority: 20,
            },
            {
              name: 'vendor-naive',
              // naive-ui 及其 css-in-js / 运行时依赖
              test: /[\\/]node_modules[\\/](?:naive-ui|vueuc|css-render|@css-render|vooks|evtd|seemly|treemate|async-validator|date-fns|@vicons|highlight\.js)[\\/]/,
              priority: 10,
            },
          ],
        },
      },
    },
  },
  server: {
    port: 5173,
    // 允许 ?raw 引入仓库根 docs/（使用说明.md——帮助弹窗与说明书同一内容源）
    fs: {
      allow: ['..'],
    },
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:7861',
        changeOrigin: false,
      },
    },
  },
})
