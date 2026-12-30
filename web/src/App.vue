<script setup lang="ts">
import { NConfigProvider, NGlobalStyle, NMessageProvider, NDialogProvider } from 'naive-ui'
import { componentLocale, dateLocale, isRTL } from './i18n/naive'
import AppInner from './AppInner.vue'
import WorkspaceShell from './WorkspaceShell.vue'
import { projectId } from './workspace'

const hosted = !projectId
import { useThemeStore } from './theme/theme'

/** 主题（深/浅/跟随系统）由 theme/theme.ts 统一驱动：
 *  naive 主题 + 组件覆盖 + --rt-* CSS 变量都从同一个 palette 派生。 */
const theme = useThemeStore()
</script>

<template>
  <n-config-provider :theme="theme.naiveTheme" :theme-overrides="theme.themeOverrides"
                     :locale="componentLocale" :date-locale="dateLocale" :rtl="isRTL">
    <n-global-style />
    <n-message-provider :container-style="hosted ? { top: 'calc(var(--rt-tabbar-h) + 8px)' } : undefined">
      <n-dialog-provider>
        <workspace-shell v-if="hosted"><app-inner /></workspace-shell>
        <app-inner v-else />
      </n-dialog-provider>
    </n-message-provider>
  </n-config-provider>
</template>
