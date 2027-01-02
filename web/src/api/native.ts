/** pywebview 原生能力（GUI 模式可用；浏览器模式下全部退回 null/no-op） */

export interface WindowInfo {
  id: string
  slot: number
  primary: boolean
  homeSlot: number | null
  platform: string
  frameless: boolean
  maximized: boolean
  fullscreen: boolean
}
interface PywebviewApi {
  draft_profile?(): Promise<string | null>
  window_info?(): Promise<WindowInfo>
  window_action?(action: string): Promise<boolean>
  open_workspace?(token: string, x?: number, y?: number): Promise<unknown>
  tab_preview?(token: string, image: string, grab: number[], point?: number[]): Promise<void>
  tab_preview_move?(token: string, x:number, y:number): Promise<void>
  move_tab_window?(x:number, y:number, grabX:number, grabY:number): Promise<boolean>
  workspace_drop_target?(...coords: [] | [screenX: number, screenY: number]): Promise<string | null>
  close_window?(reason?: 'close'): Promise<void>
  reconnect_reply?(token: string, status: 'busy' | 'cancel' | 'retry' | 'confirm'): Promise<boolean>
  set_ui_locale?(locale: string): Promise<void>
  pick_directory(): Promise<string | null>
  pick_game_files?(): Promise<string[]>
  pick_package?(operation: string, multiple: boolean): Promise<
    { paths: string[]; ticket: string } | { error: 'unavailable' | 'invalid' } | null>
  claim_package?(ticket: string, operation: string, paths: string[]): Promise<boolean>
  enable_package_drop?(): Promise<string>
  pick_zip(): Promise<string | null>
  open_folder(path: string): Promise<void>
  open_url(url: string): Promise<void>
}

declare global {
  interface Window {
    pywebview?: { api: PywebviewApi }
  }
}

let readyPromise: Promise<boolean> | null = null

/** 等待 pywebview 注入完成（pywebviewready 事件），超时 2s 视为浏览器模式 */
export function nativeReady(): Promise<boolean> {
  if (window.pywebview) return Promise.resolve(true)
  if (!readyPromise) {
    readyPromise = new Promise((resolve) => {
      const timer = setTimeout(() => resolve(false), 2000)
      window.addEventListener('pywebviewready', () => {
        clearTimeout(timer)
        resolve(true)
      }, { once: true })
    })
  }
  return readyPromise
}

export async function pickDirectory(): Promise<string | null> {
  if (!(await nativeReady())) return null
  return window.pywebview!.api.pick_directory()
}

export async function pickGameFiles(): Promise<string[]> {
  return await window.pywebview?.api.pick_game_files?.() ?? []
}

export async function pickZip(): Promise<string | null> {
  if (!(await nativeReady())) return null
  return window.pywebview!.api.pick_zip()
}

export async function openFolder(path: string): Promise<void> {
  if (!(await nativeReady())) return
  return window.pywebview!.api.open_folder(path)
}

/** 外部浏览器打开 URL：GUI 模式走原生桥（WebView2 里 window.open 不可靠），浏览器模式直接开 */
export async function openUrl(url: string): Promise<void> {
  if (window.pywebview) {
    return window.pywebview.api.open_url(url)
  }
  window.open(url, '_blank', 'noopener')
}

export function isGui(): boolean {
  return !!window.pywebview
}
