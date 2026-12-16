export function projectRepairRoute(projectName: string) {
  return projectName
    ? { path: '/projects', query: { repair: projectName } }
    : null
}
