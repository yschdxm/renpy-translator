import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

// 前端单测：jsdom 环境跑纯逻辑与组件（主题、页面骨架、分页、滚动位置保留）。
// 布局几何（末行是否被遮挡）jsdom 量不了，那部分走 scripts/layout-check.mjs。
export default defineConfig({
  plugins: [vue()],
  // 与 vite.config.ts 对齐，允许产品界面读取仓库根的帮助说明和更新日志。
  server: { fs: { allow: ['..'] } },
  test: {
    environment: 'jsdom',
    maxWorkers: 4,
    coverage: {
      provider: 'v8',
      include: ['src/**/*.ts', 'src/**/*.vue'],
      exclude: ['src/**/*.d.ts'],
      reporter: ['text-summary', 'json-summary', 'json'],
    },
    include: ['tests/**/*.spec.ts'],
  },
})
