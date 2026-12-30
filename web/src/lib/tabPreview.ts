/** 只渲染标签本身。保留当前字体、主题、图标和截断，不截取屏幕或编辑器。 */
const properties = [
  'box-sizing', 'display', 'width', 'height', 'max-width', 'min-width', 'max-height',
  'padding', 'margin', 'border', 'border-radius', 'background-color', 'color', 'opacity',
  'font-family', 'font-size', 'font-weight', 'font-style', 'line-height', 'letter-spacing',
  'text-align', 'text-overflow', 'overflow', 'white-space', 'direction', 'vertical-align',
  'align-items', 'justify-content', 'gap', 'flex', 'flex-direction', 'fill', 'stroke', 'stroke-width',
  'stroke-linecap', 'stroke-linejoin', 'transform', 'transform-origin',
]

export async function tabPreview(slot: HTMLElement, width: number, height: number): Promise<string> {
  const copy = slot.cloneNode(true) as HTMLElement
  const nodes = [slot, ...slot.querySelectorAll('*')]
  const clones = [copy, ...copy.querySelectorAll<HTMLElement | SVGElement>('*')]
  for (const [index, element] of nodes.entries()) {
    const style = getComputedStyle(element)
    const target = clones[index]!
    target.removeAttribute('style')
    for (const property of properties) {
      target.style.setProperty(property, style.getPropertyValue(property))
    }
  }
  // 移除跟随鼠标的平移，只按实际设备像素缩放一次。
  copy.style.transform = 'none'
  const rect = slot.getBoundingClientRect()
  const content = new XMLSerializer().serializeToString(copy)
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${rect.width} ${rect.height}" preserveAspectRatio="none"><foreignObject width="100%" height="100%">${content}</foreignObject></svg>`
  const image = new Image()
  image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg)
  await image.decode()
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  canvas.getContext('2d')!.drawImage(image, 0, 0, width, height)
  return canvas.toDataURL('image/png')
}
