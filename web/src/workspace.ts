/** A document is permanently bound to one target. Never consult the active tab during a request. */

const frame = window.frameElement as HTMLIFrameElement | null
export const projectId = frame?.dataset.project || ''
export const sessionId = frame?.dataset.sid || ''
export const projectBase = projectId ? '/p/' + projectId : ''
export const globalRoutes = new Set(['/projects', '/backups', '/settings', '/models', '/paths',
  '/fonts', '/schedule', '/preferences', '/mcp-access', '/logs', '/usage', '/sponsor'])
export const projectRoutes = new Set(['/overview', '/translation', '/project-language', '/strings', '/dialogue',
  '/names', '/glossary', '/font-config', '/export', '/story-graph', '/relations'])

export interface WorkspaceHost {
  open(name: string, path?: string, expected?: string): Promise<void>
  home(path: string): void
  close(): Promise<void>
  prepareMaintenance?(name: string, project?: string, generation?: number): Promise<boolean>
  shortcut?(event: KeyboardEvent): void
}
declare global {
  interface Window {
    rtWorkspace?: WorkspaceHost
    rtFlush?: () => boolean
    rtRoute?: () => string
    rtNavigate?: (path: string) => void
  }
}
export function scopedUrl(url: string): string {
  if (!url.startsWith('/api/')) return url
  const path = url.slice(4)
  const base = sessionId ? '/api/sessions/' + sessionId : '/api'
  if (/^\/session(\?|$)/.test(path))
    return (sessionId ? base : '/api/bootstrap') + path.slice('/session'.length)
  if (path.startsWith('/current/embedded/review/')) {
    const question = path.replace(/^\/current\/embedded\/review\/([^/]+)\/([^/]+)\/rows\//,
      '/jobs/$1/questions/$2/embedded/rows/')
    if (question !== path) return base + question
  }
  if (sessionId && path.startsWith('/current/')) return base + path.slice('/current'.length)
  if (sessionId && /^\/(jobs|prompts)([/?]|$)/.test(path)) return base + path
  return url
}
