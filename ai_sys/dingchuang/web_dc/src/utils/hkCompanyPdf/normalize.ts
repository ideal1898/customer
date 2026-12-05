/**
 * 香港公司注册处 PDF 文本归一化。
 *
 * 实测：内嵌字体使用 CJK 兼容表意文字 / 康熙部首（U+2F00–U+2FDF、U+F900–U+FAFF）
 * 与私用区 PUA 造字（U+E230=港、U+E11A=峯），不做处理会出现「萬?工業大廈」「?元」。
 *
 * 两个坑（务必保留）：
 * 1. 只对兼容表意文字逐字符 NFKC，不做全文 NFKC —— 全文 NFKC 会改掉全角标点，
 *    破坏下游的表头锚点。
 * 2. 不要全局去掉「数字 空格 数字」—— 会把表格里相邻单元格的
 *    「10000 10000 0」粘成 10000100000。编号类字段单独用 compactSerial()。
 */

const PUA_MAP: Record<number, string> = {
  0xe230: '港',
  0xe11a: '峯',
  0xf0dd: '✔',
  0xf0fc: '✔',
  0xf0a8: '→',
  0xf022: '',
  0xe038: '',
}

export function normalizeHkText(text: string): string {
  let out = ''
  for (const ch of text) {
    const cp = ch.codePointAt(0) ?? 0
    if ((cp >= 0x2f00 && cp <= 0x2fdf) || (cp >= 0xf900 && cp <= 0xfaff)) {
      out += ch.normalize('NFKC')
    } else if (Object.prototype.hasOwnProperty.call(PUA_MAP, cp)) {
      out += PUA_MAP[cp]
    } else if (cp === 0x3000 || cp === 0xa0) {
      out += ' '
    } else {
      out += ch
    }
  }
  return out
}

/** 仅用于证件编号：把「8 1 2 0 1 5 9 2 - 0 0 0 - 09 - 26 - 8」压成标准写法。 */
export function compactSerial(s: string): string {
  return s
    .replace(/\s+-\s+/g, '-')
    .replace(/(?<=\d)\s+(?=\d)/g, '')
    .trim()
}

/** 清理中文地址里由排版产生的空格，保留英文地址中的正常空格。 */
export function compactCjkAddress(s: string): string {
  return s
    .replace(/([\u4e00-\u9fff])\s+(?=[0-9A-Za-z])/g, '$1')
    .replace(/([0-9A-Za-z])\s+(?=[\u4e00-\u9fff])/g, '$1')
    .replace(/\s{2,}/g, ' ')
    .trim()
}

/** dd/mm/yyyy → yyyy-mm-dd；无法解析时返回 null。 */
export function toIsoDate(s: string | null | undefined): string | null {
  if (!s) return null
  const m = s.match(/^(\d{2})\/(\d{2})\/(\d{4})$/)
  if (m) return `${m[3]}-${m[2]}-${m[1]}`
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s
  return null
}
