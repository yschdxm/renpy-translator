import { tr } from '../i18n'
/** 字体预览用：按 URL 把字体加载进浏览器，页面用唯一字体族名引用。
 *
 * 同一个 URL 只加载一次（各页面、各行共用）；加载失败不缓存，重试会重新请求。
 */

/** 预览用的固定示例文字：中文、拉丁字母与数字各占一部分 */
export const PREVIEW_CJK = '天地玄黄 宇宙洪荒'
export const PREVIEW_LATIN = 'AaBb 0123'
export const PREVIEW_SAMPLE = `${PREVIEW_CJK} ${PREVIEW_LATIN}`
/** 判定字体有没有中文字形用的探针文字 */
export const CJK_PROBE = '天地玄黄宇宙洪荒'

export interface FontTargetInfo {
  locale: string
  name?: string
  native?: string
  layer?: string
  directory?: string
  rtl?: boolean
}

export interface TargetSample {
  /** 示例文字（目标文字部分，用于缺字方框展示） */
  text: string
  /** 探针文字（不含空格，用于字形覆盖检测） */
  probe: string
  /** 完整预览文字（目标示例 + 拉丁/数字） */
  sample: string
  /** 排版方向 */
  dir: 'ltr' | 'rtl'
  /** 是否右向文字 */
  rtl: boolean
  /** 目标文字显示标签 */
  label: string
  /** 是否具备针对该目标的探针（false 表示无法自动检测，不能声称可用） */
  verifiable: boolean
  /** 方向或复杂排版风险提示 */
  riskNote: string
}

const TARGET_SAMPLES: Record<string, {
  text: string
  label: string
  rtl?: boolean
  riskNote?: string
}> = {
  'zh-Hans': { text: PREVIEW_CJK, get label() { return tr('中文') } },
  'zh-Hant': { text: tr('天地玄黃 宇宙洪荒'), get label() { return tr('繁体中文') } },
  ja: { text: tr('こんにちは 世界'), get label() { return tr('日语') } },
  ko: { text: '안녕하세요 세계', get label() { return tr('韩语') } },
  en: { text: 'Hello world', get label() { return tr('英语') } },
  es: { text: '¡Hola, mañana!', get label() { return tr('西班牙语') } },
  fr: { text: 'Bonjour, déjà été', get label() { return tr('法语') } },
  pt: { text: 'Olá, coração', get label() { return tr('葡萄牙语') } },
  it: { text: 'Ciao, perché sì', get label() { return tr('意大利语') } },
  de: { text: 'Hallo, Grüße schön', get label() { return tr('德语') } },
  nl: { text: 'Hallo, wereld', get label() { return tr('荷兰语') } },
  sv: { text: 'Hej, åäö värld', get label() { return tr('瑞典语') } },
  da: { text: 'Hej, æøå verden', get label() { return tr('丹麦语') } },
  no: { text: 'Hei, æøå verden', get label() { return tr('挪威语') } },
  fi: { text: 'Hei, ääkköset', get label() { return tr('芬兰语') } },
  pl: { text: 'Zażółć gęślą', get label() { return tr('波兰语') } },
  cs: { text: 'Příliš žluťoučký', get label() { return tr('捷克语') } },
  ro: { text: 'Bună, țară școală', get label() { return tr('罗马尼亚语') } },
  hu: { text: 'Helló, árvíztűrő', get label() { return tr('匈牙利语') } },
  tr: { text: 'Merhaba, çağrı ışığı', get label() { return tr('土耳其语') } },
  vi: { text: 'Xin chào thế giới', get label() { return tr('越南语') } },
  id: { text: 'Halo dunia', get label() { return tr('印度尼西亚语') } },
  ms: { text: 'Helo dunia', get label() { return tr('马来语') } },
  fil: { text: 'Kamusta mundo', get label() { return tr('菲律宾语') } },
  ru: { text: 'Привет мир', get label() { return tr('俄语') } },
  uk: { text: 'Привіт світ', get label() { return tr('乌克兰语') } },
  bg: { text: 'Здравей свят', get label() { return tr('保加利亚语') } },
  sr: { text: 'Здраво свете', get label() { return tr('塞尔维亚语') } },
  el: { text: 'Γεια σου κόσμε', get label() { return tr('希腊语') } },
  ar: {
    text: 'مرحبا بالعالم',
    get label() { return tr('阿拉伯语') },
    rtl: true,
    riskNote: '阿拉伯语为右向文字（RTL）且需连字整形；导出前请确认字体与引擎排版支持。',
  },
  fa: {
    text: 'سلام دنیا',
    get label() { return tr('波斯语') },
    rtl: true,
    riskNote: '波斯语为右向文字（RTL）且需连字整形；导出前请确认字体与引擎排版支持。',
  },
  he: {
    text: 'שלום עולם',
    get label() { return tr('希伯来语') },
    rtl: true,
    riskNote: '希伯来语为右向文字（RTL）；导出前请确认字体与引擎方向支持。',
  },
  ur: {
    text: 'سلام دنیا',
    get label() { return tr('乌尔都语') },
    rtl: true,
    riskNote: '乌尔都语为右向文字（RTL）且需连字整形；导出前请确认字体与引擎排版支持。',
  },
  hi: {
    text: 'नमस्ते दुनिया',
    get label() { return tr('印地语') },
    riskNote: '印地语为天城文复杂排版脚本；导出前请确认字体连写与元音标记正常。',
  },
  mr: {
    text: 'नमस्कार जग',
    get label() { return tr('马拉地语') },
    riskNote: '马拉地语为天城文复杂排版脚本；导出前请确认字体连写与元音标记正常。',
  },
  bn: {
    text: 'হ্যালো বিশ্ব',
    get label() { return tr('孟加拉语') },
    riskNote: '孟加拉语为复杂排版脚本；导出前请确认字体连写与元音标记正常。',
  },
  ta: {
    text: 'வணக்கம் உலகம்',
    get label() { return tr('泰米尔语') },
    riskNote: '泰米尔语为复杂排版脚本；导出前请确认字体连写与元音标记正常。',
  },
  te: {
    text: 'నమస్కారం ప్రపంచం',
    get label() { return tr('泰卢固语') },
    riskNote: '泰卢固语为复杂排版脚本；导出前请确认字体连写与元音标记正常。',
  },
  th: {
    text: 'สวัสดีชาวโลก',
    get label() { return tr('泰语') },
    riskNote: '泰语含声调与上下标组合字符，且无空格分词；导出前请确认换行与字形正常。',
  },
  km: {
    text: 'សួស្តីពិភពលោក',
    get label() { return tr('高棉语') },
    riskNote: '高棉语含复杂组合字形，且无空格分词；导出前请确认字体与排版正常。',
  },
  my: {
    text: 'မင်္ဂလာပါ ကမ္ဘာ',
    get label() { return tr('缅甸语') },
    riskNote: '缅甸语含复杂组合字形；导出前请确认字体与引擎排版支持。',
  },
}

/** 按项目目标返回字体预览示例、探针与风险提示。缺省视为 zh-Hans。 */
export function fontSampleFor(target?: FontTargetInfo | null): TargetSample {
  if (!target || !target.locale || target.locale === 'zh-Hans') {
    return {
      text: PREVIEW_CJK,
      probe: CJK_PROBE,
      sample: PREVIEW_SAMPLE,
      dir: 'ltr',
      rtl: false,
      label: target?.name || '中文',
      verifiable: true,
      riskNote: '',
    }
  }
  const entry = TARGET_SAMPLES[target.locale]
  const rtl = Boolean(target.rtl ?? entry?.rtl)
  const label = target.name || entry?.label || target.native || target.locale
  if (!entry) {
    return {
      text: target.native || PREVIEW_LATIN,
      probe: '',
      sample: `${target.native || PREVIEW_LATIN} ${PREVIEW_LATIN}`.trim(),
      dir: rtl ? 'rtl' : 'ltr',
      rtl,
      label,
      verifiable: false,
      riskNote: rtl
        ? `${label}${tr('为右向文字（RTL）；当前无法自动检测缺字，导出前请确认字体与引擎排版支持。')}`
        : `${tr('当前无法自动检测')}${label}${tr('的字形覆盖，请勿仅凭预览判定字体可用。')}`,
    }
  }
  return {
    text: entry.text,
    probe: entry.text.replace(/\s+/g, ''),
    sample: `${entry.text} ${PREVIEW_LATIN}`,
    dir: rtl ? 'rtl' : 'ltr',
    rtl,
    label,
    verifiable: true,
    riskNote: tr(entry.riskNote || '') || (rtl ? `${label}${tr('为右向文字（RTL）；导出前请确认字体与引擎排版支持。')}` : ''),
  }
}

export type GlyphCoverage = 'covered' | 'missing' | 'unknown'

/** 检测字体对探针字符的覆盖情况；画布不可用或无探针时返回 'unknown'（不误判为可用）。 */
export function checkGlyphCoverage(family: string, text: string): GlyphCoverage {
  if (!text) return 'unknown'
  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return 'unknown'
  const size = 48
  const width = Math.max(64, size * text.length * 2)
  const height = size * 2
  canvas.width = width
  canvas.height = height
  const draw = (fallback: string) => {
    ctx.font = `${size}px "${family}", ${fallback}`
    ctx.textBaseline = 'top'
    ctx.clearRect(0, 0, width, height)
    ctx.fillText(text, 0, 0)
    return ctx.getImageData(0, 0, width, height).data
  }
  const base = draw('serif')
  for (const fallback of ['sans-serif', 'monospace']) {
    const other = draw(fallback)
    for (let i = 0; i < base.length; i++) {
      if (base[i] !== other[i]) return 'missing'
    }
  }
  return 'covered'
}

/** 字体本身是否提供这些字符的字形（缺字时浏览器会悄悄回退到系统字体）。
 *
 * 量宽度分不出回退；这里把同一段文字分别配三种回退字体画到画布上逐像素
 * 比较：字体自己有字形时三次完全一致，缺字时回退到的系统字体不同、画面
 * 也就不同。画布不可用时按「有」处理，不拦预览。 */
export function hasGlyphs(family: string, text: string): boolean {
  return checkGlyphCoverage(family, text) !== 'missing'
}

const families = new Map<string, string>()
const pending = new Map<string, Promise<string>>()

/** 某个 URL 对应的字体族名（固定不变） */
export function fontFamilyFor(url: string): string {
  let family = families.get(url)
  if (!family) {
    family = `rt-font-preview-${families.size + 1}`
    families.set(url, family)
  }
  return family
}

/** 把地址写进 url("...")：只转义 CSS 字符串里不能直接出现的字符。
 *
 * 不能对整个地址做 encodeURI——调用方给的查询参数已经按段编码过，
 * 再编码一次会把 %3A 变成 %253A，服务器解不出来。 */
function cssUrl(url: string): string {
  return url.replace(/[^\x21-\x7e]|[<>"{}|\\]/g, (ch) => encodeURIComponent(ch))
}

/** 加载并注册字体，返回字体族名；失败以异常拒绝 */
export function loadFontFace(url: string): Promise<string> {
  const cached = pending.get(url)
  if (cached) return cached
  const family = fontFamilyFor(url)
  const task = (async () => {
    if (typeof FontFace === 'undefined' || typeof document === 'undefined'
        || !document.fonts) {
      throw new Error(tr('当前环境不支持字体预览'))
    }
    const face = new FontFace(family, `url("${cssUrl(url)}")`)
    await face.load()
    document.fonts.add(face)
    return family
  })()
  pending.set(url, task)
  task.catch(() => pending.delete(url))
  return task
}
