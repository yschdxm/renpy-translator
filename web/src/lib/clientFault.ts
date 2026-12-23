import { tr } from '../i18n'
// 只发送错误类别与资源位置，不带页面内容、完整 URL、异常消息或参数。
let last = 0

export function reportClientFault(source: string, error: unknown, _info?: string) {
  if (Date.now() - last < 2000) return
  last = Date.now()
  const id = Array.from(crypto.getRandomValues(new Uint8Array(6)),
    byte => byte.toString(16).padStart(2, '0')).join('')
  const frame = error instanceof Error ? error.stack?.match(/[\w.-]+\.(?:js|vue|ts):\d+:\d+/)?.[0] : ''
  const type = error instanceof Error && /^\w{1,60}$/.test(error.name) ? error.name : 'Error'
  const notice = document.createElement('button')
  notice.className = 'rt-client-fault'
  notice.type = 'button'
  notice.setAttribute('role', 'alert')
  notice.textContent = tr('界面异常 · 错误编号 ') + id + tr(' · 点击关闭')
  notice.onclick = () => notice.remove()
  document.querySelector('.rt-client-fault')?.remove()
  document.body.appendChild(notice)
  void fetch('/api/logs/client', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, source, type, frame: frame || '' }),
  }).then(response => {
    if (!response.ok) throw new Error()
  }).catch(() => {
    notice.textContent = tr('日志服务不可用，请保留此信息 · ') + id + ' ' + source + ' ' + type + ' ' + (frame || '')
  })
}
