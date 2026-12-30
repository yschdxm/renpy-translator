export function projectRepairRoute(name: string, id?: string, generation?: number) {
  if (!name || !id || !generation || !Number.isSafeInteger(generation) || generation < 1) return null
  return { path: '/projects', query: { repair: name, project_id: id, generation: String(generation) } }
}
