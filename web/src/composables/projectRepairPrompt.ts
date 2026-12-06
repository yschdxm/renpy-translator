/** 是否展示旧项目更新提醒；更新日志优先，跳过状态仅保留本次运行。 */
export function shouldPromptProjectRepair(
  projectName: string,
  needed: boolean,
  changelogSettled: boolean,
  changelogVisible: boolean,
  skipped: ReadonlySet<string>,
): boolean {
  return Boolean(
    projectName && needed && changelogSettled && !changelogVisible
    && !skipped.has(projectName),
  )
}
