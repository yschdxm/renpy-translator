<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NEmpty } from 'naive-ui'
import { RefreshOutline } from '@vicons/ionicons5'
import { tr } from '../i18n'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageHeader from '../components/PageHeader.vue'
import ProjectLanguagePanel from '../components/ProjectLanguagePanel.vue'
import { renderIcon } from '../components/icons'
import { useSessionStore } from '../stores/session'
import { usePageScroll } from '../composables/usePageScroll'

const session = useSessionStore()
const router = useRouter()
const panelRef = ref<InstanceType<typeof ProjectLanguagePanel> | null>(null)

function refresh() {
  return panelRef.value?.refresh()
}

function onChanged() {
  void session.refresh().catch(() => {})
}

usePageScroll(refresh)
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header help-section="21" :title="tr('项目语言')" :subtitle="session.currentProject || undefined" />
        </template>
        <template #actions>
          <n-button v-if="session.currentProject" size="small"
                    :loading="panelRef?.loading" :disabled="!!panelRef?.busy || panelRef?.loading"
                    :render-icon="renderIcon(RefreshOutline)"
                    :title="tr('刷新')" :aria-label="tr('刷新')" @click="refresh" />
        </template>
      </page-toolbar>
    </template>

    <n-empty v-if="!session.currentProject" :description="tr('未打开项目')">
      <template #extra>
        <n-button type="primary" @click="router.push('/projects')">{{ tr('前往项目库') }}</n-button>
      </template>
    </n-empty>

    <project-language-panel v-else standalone ref="panelRef" @changed="onChanged" />
  </page-shell>
</template>
