export function projectRepairRoute(projectName: string) {
  return projectName
    ? { path: '/projects', query: { repair: projectName } }
    : null
}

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
