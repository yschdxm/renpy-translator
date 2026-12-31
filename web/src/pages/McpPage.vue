<script setup lang="ts">
import { tr } from '../i18n'
/** MCP 接入页：让 AI 编程助手（Claude Code 等）经 Streamable HTTP 操作本工具 */
import { computed, onMounted, ref } from 'vue'
import {
  NButton, NCard, NInput, NSelect, NSpace, NSwitch, NTag, NText, useMessage,
} from 'naive-ui'
import { CopyOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import { usePageLoad } from '../composables/usePageLoad'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import { usePageScroll } from '../composables/usePageScroll'

const message = useMessage()

interface McpSettings {
  enabled: boolean; tool_mode: string; has_token: boolean; endpoint: string
}
const mcp = ref<McpSettings>({
  enabled: false, tool_mode: 'curated', has_token: false, endpoint: '',
})
const mcpTokenPlain = ref('')   // 仅生成后展示一次
const mcpBusy = ref(false)

const { loading, failed, refresh } = usePageLoad(
  () => api.get<McpSettings>('/api/settings/mcp'),
  state => {
    mcp.value = state
    if (!state.has_token) mcpTokenPlain.value = ''
  },
  e => toastError(message, e),
)
const locked = computed(() => mcpBusy.value || loading.value || failed.value)

async function setMcpEnabled(v: boolean) {
  if (locked.value) return
  mcpBusy.value = true
  try {
    mcp.value = await api.put<McpSettings>('/api/settings/mcp', { enabled: v })
    toastOk(message, v ? tr('MCP 已启用') : tr('MCP 已关闭'))
  } catch (e) {
    toastError(message, e)
    await refresh()
  } finally {
    mcpBusy.value = false
  }
}

async function setMcpMode(v: string) {
  if (locked.value) return
  mcpBusy.value = true
  try {
    mcp.value = await api.put<McpSettings>('/api/settings/mcp', { tool_mode: v })
    toastOk(message, v === 'full'
      ? tr('已切到全量工具：客户端需重新连接才能看到新列表')
      : tr('已切回精选工具：客户端需重新连接才能看到新列表'))
  } catch (e) {
    toastError(message, e)
    await refresh()
  } finally {
    mcpBusy.value = false
  }
}

async function genMcpToken() {
  if (locked.value) return
  mcpBusy.value = true
  try {
    const data = await api.post<McpSettings & { token: string }>(
      '/api/settings/mcp/token')
    mcpTokenPlain.value = data.token
    mcp.value = { ...mcp.value, has_token: true }
    toastOk(message, tr('Token 已生成（仅显示这一次，请立即复制保存）'))
  } catch (e) {
    toastError(message, e)
  } finally {
    mcpBusy.value = false
  }
}

async function clearMcpToken() {
  if (locked.value) return
  mcpBusy.value = true
  try {
    mcp.value = await api.del<McpSettings>('/api/settings/mcp/token')
    mcpTokenPlain.value = ''
    toastOk(message, tr('Token 已清除（当前无 token，仅本机可直连）'))
  } catch (e) {
    toastError(message, e)
  } finally {
    mcpBusy.value = false
  }
}

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    toastOk(message, tr('已复制'))
  } catch {
    message.warning(tr('剪贴板不可用，请手动复制'))
  }
}

onMounted(refresh)
usePageScroll(() => { if (!mcpBusy.value) return refresh() })
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('MCP 接入')" help-section="16" />
        </template>
        <template #refresh><page-refresh :failed="failed" :loading="loading" :disabled="mcpBusy" @refresh="refresh" /></template>
      </page-toolbar>
    </template>

    <div class="page-narrow page-stack">

    <n-card v-if="mcp.endpoint || !failed" size="small">
      <n-space vertical :size="12">
        <n-text depth="3" class="rt-field-hint">
          {{ tr('让 Claude Code、Cursor 等 MCP 客户端直接操作本工具：翻译、导出、定时任务等全部功能。 仅监听本机；可选 token 只保护 /mcp 端点（不影响 WebUI 的 /api）。') }}
        </n-text>
        <n-space align="center" wrap>
          <n-text class="rt-fs13">{{ tr('启用') }}</n-text>
          <n-switch :disabled="locked" :value="mcp.enabled" @update:value="setMcpEnabled" />
          <n-text v-if="mcp.endpoint" depth="3" class="rt-fs12 rt-path-text">
            {{ tr('端点：') }}{{ mcp.endpoint }}
          </n-text>
          <n-button v-if="mcp.endpoint" size="tiny" quaternary
                    :render-icon="renderIcon(CopyOutline)"
                    @click="copyText(mcp.endpoint)">{{ tr('复制') }}</n-button>
        </n-space>
        <n-space align="center" wrap>
          <n-text class="rt-fs13">{{ tr('工具范围') }}</n-text>
          <n-select :disabled="locked" :value="mcp.tool_mode" size="small" class="mcp-mode-select"
                    :options="[
                      { label: tr('精选（30 个高层工具，推荐）'), value: 'curated' },
                      { label: tr('全量模式，提供全部上百个工具'), value: 'full' },
                    ]" @update:value="setMcpMode" />
          <n-text depth="3" class="rt-field-hint">
            {{ tr('切换后客户端需重新连接刷新工具列表') }}
          </n-text>
        </n-space>
        <n-space align="center" wrap>
          <n-text class="rt-fs13">Token</n-text>
          <n-tag size="small" :type="mcp.has_token ? 'success' : 'default'">
            {{ mcp.has_token ? tr('已设置') : tr('未设置') }}
          </n-tag>
          <n-button size="small" :disabled="locked" @click="genMcpToken">
            {{ mcp.has_token ? tr('重新生成') : tr('生成') }}
          </n-button>
          <n-button v-if="mcp.has_token" :disabled="locked" size="small" quaternary
                    @click="clearMcpToken">{{ tr('清除') }}</n-button>
          <n-input v-if="mcpTokenPlain" :value="mcpTokenPlain" readonly
                   size="small" class="mcp-token-input"
                   @focus="($event.target as HTMLInputElement).select()" />
          <n-button v-if="mcpTokenPlain" size="tiny" quaternary
                    :render-icon="renderIcon(CopyOutline)"
                    @click="copyText(mcpTokenPlain)">{{ tr('复制') }}</n-button>
        </n-space>
        <n-text depth="3" class="rt-field-hint rt-path-text">
          {{ tr('客户端配置示例（Claude Code）：claude mcp add --transport http renpy') }}
          {{ mcp.endpoint || 'http://127.0.0.1:7861/mcp/' }}
          <template v-if="mcp.has_token">
            --header "Authorization: Bearer &lt;token&gt;"
          </template>
          {{ tr('，详见说明书第 16 章。') }}
        </n-text>
      </n-space>
    </n-card>
    </div>
  </page-shell>
</template>

<style scoped>
.mcp-mode-select {
  inline-size: min(260px, 100%);
}
.mcp-token-input {
  inline-size: min(340px, 100%);
}
</style>
