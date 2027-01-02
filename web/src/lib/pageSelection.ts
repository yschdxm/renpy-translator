// 全选状态仅取本页可选项的交集，不能用跨页选中总数推断。
export function pageSelection<T>(page: readonly T[], includes: (item: T) => boolean) {
  const count = page.filter(includes).length
  return {
    checked: count > 0 && count === page.length,
    partial: count > 0 && count < page.length,
    empty: !page.length,
  }
}
