<script setup lang="ts">
import { tr } from '../i18n'
import { useRoute } from 'vue-router'
import { NEmpty } from 'naive-ui'
import { computed } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'

const route = useRoute()
const title = computed(() => typeof route.meta.title === 'string' ? tr(route.meta.title) : tr('该页面'))
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="title" />
        </template>
      </page-toolbar>
    </template>
    <n-empty :description="`${title}${tr(' 将在后续阶段迁移')}`" style="margin-top: 80px" />
  </page-shell>
</template>
