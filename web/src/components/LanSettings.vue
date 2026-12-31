<script setup lang="ts">
import { computed, onDeactivated, ref } from 'vue'
import { NAlert, NAutoComplete, NButton, NForm, NFormItem, NInput, NInputNumber, NModal, NSpace, NSwitch, NText, useMessage } from 'naive-ui'
import { api, copyWithFeedback, toastError, toastOk } from '../api/client'
import { tr } from '../i18n'

interface LanInfo {
  enabled: boolean
  running: boolean
  managed: boolean
  host: string
  host_unavailable?: boolean
  hosts: string[]
  port: number
  actual_port: number | null
  has_password: boolean
  error: string
  fingerprint: string
}
const visible = ref(false)
const busy = ref(false)
const info = ref<LanInfo>()
const host = ref('')
const enabled = ref(false)
const port = ref<number | null>(7862)
const password = ref('')
const message = useMessage()
const address = computed(() => {
  const lan = info.value
  return lan?.running && lan.actual_port != null ? `https://${lan.host}:${lan.actual_port}` : ''
})
const portNotice = computed(() => {
  const lan = info.value
  if (!address.value || !lan || lan.actual_port === lan.port) return ''
  return tr('端口 {port} 不可用，已自动改用 {actual}。')
    .replace('{port}', String(lan.port)).replace('{actual}', String(lan.actual_port))
})
const locked = computed(() => busy.value || info.value?.managed)
const invalid = computed(() => {
  if (!enabled.value) return info.value?.host_unavailable && !info.value.enabled
  return !host.value.trim() || !port.value ||
    ((!info.value?.has_password || !!password.value) && password.value.length < 12)
})

function fill(value: LanInfo) {
  info.value = value
  host.value = value.host_unavailable && !value.managed ? value.hosts[0] ?? '' : value.host
  port.value = value.port
  enabled.value = value.enabled
  password.value = ''
}
let version = 0
onDeactivated(() => {
  version++
  visible.value = false
  password.value = ''
})
async function open() {
  if (busy.value) return
  busy.value = true
  try {
    const ticket = ++version
    const snapshot = await api.get<LanInfo>('/api/lan')
    if (ticket !== version) return
    fill(snapshot)
    visible.value = true
  } catch (error) { toastError(message, error) }
  finally { busy.value = false }
}
async function save() {
  if (locked.value || invalid.value) return
  busy.value = true
  try {
    fill(await api.put<LanInfo>('/api/lan', {
      enabled: enabled.value, host: !enabled.value && info.value?.host_unavailable ? info.value.host : host.value.trim(),
      port: port.value ?? info.value?.port,
      password: enabled.value ? password.value : '',
    }))
    if (portNotice.value) message.warning(portNotice.value)
    else toastOk(message, tr('配置已保存'))
  } catch (error) { toastError(message, error) }
  finally { busy.value = false }
}
</script>

<template>
  <n-button size="small" :loading="busy && !visible" @click="open">{{ tr('局域网服务') }}</n-button>
  <n-modal class="rt-form-modal" v-model:show="visible" preset="card" :title="tr('局域网服务')" style="width: min(520px, 94vw)"
           :mask-closable="false" :closable="!busy" :close-on-esc="!busy" @after-leave="password = ''">
    <n-space v-if="info" vertical>
      <n-alert v-if="info.host_unavailable" type="warning">
        {{ tr('已保存的局域网地址已失效') }} · <bdi>{{ info.host }}</bdi>
      </n-alert>
      <n-alert v-else-if="info.error" type="error">{{ tr(info.error) }}</n-alert>
      <n-alert v-if="info.managed" type="info">{{ tr('由环境变量管理') }} · RT_LAN_*</n-alert>
      <n-alert type="warning" :show-icon="false">
        {{ tr('仅在可信网络中开启。登录者可以修改项目、运行任务并使用已配置的付费模型。') }}
      </n-alert>
      <n-space align="center">
        <n-switch v-model:value="enabled" data-test="lan-toggle" :disabled="locked" />
        <n-text>{{ tr('允许局域网访问') }}</n-text>
      </n-space>
      <n-form v-if="enabled || info.host_unavailable" label-placement="top" :disabled="locked">
        <n-form-item label="LAN IPv4">
          <n-auto-complete v-model:value="host" :options="info.hosts" :get-show="() => true" placeholder="192.168.1.10" />
        </n-form-item>
        <n-form-item v-if="enabled" :label="tr('首选端口')">
          <n-input-number v-model:value="port" :min="1024" :max="65535" :precision="0" />
        </n-form-item>
        <n-form-item v-if="enabled" :label="tr('访问密码')">
          <n-input v-model:value="password" type="password" autocomplete="new-password" :maxlength="256"
                   :placeholder="info.has_password ? tr('留空保留原密码') : tr('至少 12 个字符')" />
        </n-form-item>
      </n-form>
      <template v-if="address">
        <n-alert v-if="portNotice" type="warning" :show-icon="false">{{ portNotice }}</n-alert>
        <n-space align="center">
          <n-text type="success" strong dir="ltr">{{ address }}</n-text>
          <n-button size="small" @click="copyWithFeedback(message, address)">{{ tr('复制') }}</n-button>
        </n-space>
        <n-text>{{ tr('用户名') }} · rt</n-text>
        <n-text depth="3" class="rt-fs12">{{ tr('登录前请核对自签名证书的 SHA-256 指纹。') }}</n-text>
        <code dir="ltr" style="overflow-wrap:anywhere">{{ info.fingerprint }}</code>
      </template>
    </n-space>
    <template #footer>
      <n-space justify="end">
        <n-button :disabled="busy" @click="visible = false">{{ tr('关闭') }}</n-button>
        <n-button type="primary" :loading="busy" :disabled="!!locked || !!invalid" @click="save">
          {{ tr('应用设置') }}
        </n-button>
      </n-space>
    </template>
  </n-modal>
</template>
