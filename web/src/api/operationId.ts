/** 操作编号可以随标签移交。访问权限另由 HttpOnly 会话和工作区守卫核验。 */
export function newOperationId(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')
}

export interface PackageSelection {
  operationId: string
  ticket: string
}
