import { compactCjkAddress, compactSerial, normalizeHkText, toIsoDate } from './normalize'
import type { CompanyDraft, Confidence, DraftField, PageText, ParseCheck } from './types'

/**
 * 香港公司注册资料 PDF → 公司主体字段草稿。
 *
 * 这是纯函数：输入「逐页文本」，输出「字段值 + 来源页码 + 置信度」。
 * 不含 PDF 字节、不含原文字符串，方便在 Node 下做回归测试。
 * 受保护资料页（PI-NNC1）由 index.ts 在逐页读取时直接丢弃，永远不会传到这里。
 */
export const PARSER_VERSION = 'hk-company-pdf/1.0.0-mupdf'

type PageKind =
  | 'ci'
  | 'br'
  | 'nnc1_name'
  | 'nnc1_capital'
  | 'nnc1_founder'
  | 'nnc1_secretary_natural'
  | 'nnc1_secretary_corp'
  | 'nnc1_director_natural'
  | 'nnc1_director_corp'
  | 'nnc1_statement'
  | 'irbr1'
  | 'articles'
  | 'other'

interface ParsedPage {
  page: number
  kind: PageKind
  lines: string[]
}

export const FIELD_LABELS: Record<string, string> = {
  company_name: '公司名称（中文）',
  company_name_en: '公司名称（英文）',
  region: '注册地区',
  entity_type: '组织形式',
  credit_code: '公司注册编号',
  registered_address: '注册地址',
  legal_rep: '法定代表人/董事',
  established_date: '成立日期',
  registered_capital: '注册资本/已发行股本',
  currency: '币种',
  business_scope: '经营范围/业务性质',
  tax_type: '税务状态',
  bank_name: '主要开户行',
  status: '状态',
  remark: '备注',
}

export const EXTRA_LABELS: Record<string, string> = {
  br_certificate_no: '商业登记证号码',
  br_valid_from: 'BR 生效日期',
  br_valid_until: 'BR 届满日期',
  br_fee_hkd: 'BR 登记费及征费',
  share_count: '已发行股份数目',
  paid_up_capital: '已缴股本',
  company_secretary: '公司秘书',
  secretary_br_no: '公司秘书 BR 编号',
  tcsp_licence_no: 'TCSP 牌照编号',
  legal_status: '法律地位',
  nnc1_sign_date: 'NNC1 签署日期',
  contact_email: '联络邮箱',
  contact_phone: '联络电话',
}

const MONTHS: Record<string, string> = {
  january: '01', february: '02', march: '03', april: '04',
  may: '05', june: '06', july: '07', august: '08',
  september: '09', october: '10', november: '11', december: '12',
}

function toLines(text: string): string[] {
  return text
    .split(/\r?\n/)
    .map((l) => normalizeHkText(l).trim())
    .filter((l) => l.length > 0 && /[\u4e00-\u9fffA-Za-z0-9]/.test(l))
}

function classify(lines: string[]): PageKind {
  const t = lines.join('\n')
  if (/IRBR1|Notice to Business Registration Office/i.test(t)) return 'irbr1'
  if (/CERTIFICATE OF INCORPORATION|公司註冊證明書/i.test(t)) return 'ci'
  if (/BUSINESS REGISTRATION ORDINANCE|Certificate No\./i.test(t)) return 'br'
  if (/組織章程細則|ARTICLES OF ASSOCIATION/i.test(t)) return 'articles'
  const isNnc1 = /法團成立表格|Incorporation Form|Form\s*NNC1|表格\s*NNC1/i.test(t)
  if (!isNnc1) return 'other'
  if (/公司組成時的股本|Share Capital and Initial Shareholdings/i.test(t)) return 'nnc1_capital'
  if (/創辦成員陳述書|Statement of Founder Member/i.test(t)) return 'nnc1_statement'
  if (/首任公司秘書|First Company Secretary/i.test(t)) {
    return /公司秘書\s*\(法人團體\)|Company Secretary \(Body Corporate\)/i.test(t)
      ? 'nnc1_secretary_corp'
      : 'nnc1_secretary_natural'
  }
  if (/首任董事|First Directors/i.test(t)) {
    return /董事\s*\(法人團體\)|Director \(Body Corporate\)/i.test(t)
      ? 'nnc1_director_corp'
      : 'nnc1_director_natural'
  }
  if (/創辦成員|Founder Members/i.test(t)) return 'nnc1_founder'
  if (/建議採用的公司名稱|Proposed Company Name/i.test(t)) return 'nnc1_name'
  return 'other'
}

/**
 * NNC1 表格的填写值在版面文本里统一出现在「指明編號 / Specification No.」之后、
 * 「Page N/8頁」之前，与模板文字分离。按此锚点切块，不硬编码页码。
 */
function filledLines(lines: string[]): string[] {
  const start = lines.findIndex((l) => /指明編號|Specification No\./i.test(l))
  let end = lines.findIndex(
    (l, i) => i > start && /^Page\s*\d+\s*\/\s*\d+/i.test(l),
  )
  if (end < 0) end = lines.length
  return lines
    .slice(start + 1, end)
    .map((l) => l.trim())
    .filter((l) => l.length > 0 && /[\u4e00-\u9fffA-Za-z0-9]/.test(l))
    .filter((l) => !/^(文件參考編號|提交日期|再提交日期|已用個人密碼簽署)/.test(l))
}

function ciNames(lines: string[]): { zh: string | null; en: string | null } {
  const i = lines.findIndex((l) => /I hereby certify that/i.test(l))
  if (i < 0) return { zh: null, en: null }
  const en = lines[i + 1] ?? null
  const zh = lines[i + 2] ?? null
  return {
    en: en && /[A-Za-z]/.test(en) ? en : null,
    zh: zh && /[\u4e00-\u9fff]/.test(zh) ? zh : null,
  }
}

function brNames(lines: string[]): { zh: string | null; en: string | null } {
  const i = lines.findIndex((l) => /業務\s*\/\s*法團所用名稱|Name of Business/i.test(l))
  if (i < 0) return { zh: null, en: null }
  // 从标签行的下一行开始取，且排除「業務 / 法團所用名稱」这类含斜杠的标签。
  const win = lines.slice(i + 1, i + 10)
  return {
    zh: win.find(
      (l) => /^[\u4e00-\u9fff]{3,}$/.test(l) && !/[\/／]/.test(l) && /(公司|有限|商行|工廠|集團)/.test(l),
    ) ?? null,
    en: win.find((l) => /^[A-Z][A-Z0-9 ,.&'()-]+$/.test(l) && /LIMITED|LTD|CO\./i.test(l)) ?? null,
  }
}

function brAddress(lines: string[]): string | null {
  const i = lines.findIndex((l) => /^地\s*址$|^Address$/i.test(l))
  if (i < 0) return null
  const parts: string[] = []
  for (let j = i + 1; j < lines.length; j += 1) {
    const l = lines[j]
    if (/業務性質|Nature of Business|^法律地位$|^Status$/i.test(l)) break
    if (/^Address$/i.test(l)) continue
    parts.push(l)
  }
  return compactCjkAddress(parts.join(''))
}

function personName(filled: string[]): string | null {
  for (const l of filled) {
    if (/^\d{1,2}$/.test(l)) continue
    if (/^[\u4e00-\u9fff]{2,12}$/.test(l)) return l
    if (/^[A-Za-z][A-Za-z ,.&'-]{2,}$/.test(l)) return l
    break
  }
  return null
}

function isoFromEnglishDate(line: string | undefined): string | null {
  if (!line) return null
  const m = line.match(/(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})/)
  if (!m) return null
  const mm = MONTHS[m[2].toLowerCase()]
  if (!mm) return null
  return `${m[3]}-${mm}-${m[1].padStart(2, '0')}`
}

export interface DraftMeta {
  sha256: string
  fileName: string
  fileSize: number
  pageCount: number
}

export function extractCompanyDraft(pages: PageText[], meta: DraftMeta): CompanyDraft {
  const parsed: ParsedPage[] = pages.map((p) => ({
    page: p.page,
    kind: classify(toLines(p.text)),
    lines: toLines(p.text),
  }))
  const byKind = (k: PageKind) => parsed.find((p) => p.kind === k)
  const fields: Record<string, DraftField> = {}
  const extra: Record<string, DraftField> = {}
  const warnings: string[] = []
  const checks: ParseCheck[] = []

  function put(
    target: Record<string, DraftField>,
    labels: Record<string, string>,
    key: string,
    value: string | null | undefined,
    page: number,
    confidence: Confidence = 'high',
    note?: string,
  ) {
    if (value == null || `${value}`.trim() === '') return
    if (target[key]) return
    target[key] = {
      key,
      label: labels[key] ?? key,
      value: `${value}`.trim(),
      page,
      confidence,
      note,
    }
  }

  const ci = byKind('ci')
  const br = byKind('br')
  const nnc1Name = byKind('nnc1_name')
  const nnc1Capital = byKind('nnc1_capital')
  const nnc1Founder = byKind('nnc1_founder')
  const nnc1Director = byKind('nnc1_director_natural')
  const nnc1Secretary = byKind('nnc1_secretary_corp')
  const nnc1Statement = byKind('nnc1_statement')

  // ---- P1 公司注册证明书 ----
  if (ci) {
    const { zh, en } = ciNames(ci.lines)
    put(fields, FIELD_LABELS, 'company_name', zh, ci.page)
    put(fields, FIELD_LABELS, 'company_name_en', en, ci.page)
    const code = ci.lines.find((l) => /^\d{8}$/.test(l))
    put(fields, FIELD_LABELS, 'credit_code', code, ci.page)
    const issued = ci.lines.find((l) => /Issued on/i.test(l))
    put(fields, FIELD_LABELS, 'established_date', isoFromEnglishDate(issued), ci.page)
    if (/有限公司|a limited company/i.test(ci.lines.join('\n'))) {
      put(fields, FIELD_LABELS, 'entity_type', '有限公司', ci.page, 'review', '以 NNC1 公司类别为准')
    }
  }

  // ---- P2 商业登记证 ----
  if (br) {
    const { zh, en } = brNames(br.lines)
    put(fields, FIELD_LABELS, 'company_name', zh, br.page)
    put(fields, FIELD_LABELS, 'company_name_en', fields.company_name_en ? null : en, br.page)
    put(fields, FIELD_LABELS, 'registered_address', brAddress(br.lines), br.page)
    const natureIdx = br.lines.findIndex((l) => /業務性質|Nature of Business/i.test(l))
    if (natureIdx >= 0) {
      const nature = br.lines.slice(natureIdx + 1, natureIdx + 5).find((l) => /^[A-Za-z0-9]{2,20}$/.test(l))
      put(fields, FIELD_LABELS, 'business_scope', nature, br.page)
    }
    const dates = br.lines
      .map((l) => l.match(/^(\d{2}\/\d{2}\/\d{4})$/)?.[1])
      .filter((d): d is string => !!d)
    put(extra, EXTRA_LABELS, 'br_valid_from', toIsoDate(dates[0]), br.page)
    put(extra, EXTRA_LABELS, 'br_valid_until', toIsoDate(dates[1]), br.page)
    const certLine = br.lines.find(
      (l) => /\d/.test(l) && (l.match(/-/g)?.length ?? 0) >= 3 && !/IRDB|Specification|Page/i.test(l),
    )
    put(extra, EXTRA_LABELS, 'br_certificate_no', certLine ? compactSerial(certLine) : null, br.page)
    const fee = br.lines.find((l) => /\$[\d,]+\.\d{2}/.test(l))
    put(extra, EXTRA_LABELS, 'br_fee_hkd', fee?.match(/\$([\d,]+\.\d{2})/)?.[1] ?? null, br.page)
    if (/法人團體/i.test(br.lines.join('\n'))) {
      put(extra, EXTRA_LABELS, 'legal_status', '法人團體', br.page)
    }
  }

  // ---- NNC1 第 1–3 项：公司名称与注册地址 ----
  let nnc1Zh: string | null = null
  if (nnc1Name) {
    const f = filledLines(nnc1Name.lines)
    nnc1Zh = f.find((l) => /^[\u4e00-\u9fff]{2,}/.test(l) && /公司|有限/.test(l)) ?? null
    put(fields, FIELD_LABELS, 'company_name', nnc1Zh, nnc1Name.page)
    const nameEn = f.find((l) => /^[A-Za-z][A-Za-z ,.&'-]+$/.test(l))
    put(fields, FIELD_LABELS, 'company_name_en', fields.company_name_en ? null : nameEn, nnc1Name.page)
    if (/私人\s*Private/i.test(nnc1Name.lines.join('\n'))) {
      fields.entity_type = {
        key: 'entity_type',
        label: FIELD_LABELS.entity_type,
        value: '私人股份有限公司',
        page: nnc1Name.page,
        confidence: 'review',
        note: 'NNC1 第 2 项为勾选框，纯文本无法确认勾选项，请核对原件',
      }
    }
    const addrStart = f.findIndex((l) => /樓|室|F$/i.test(l) && /\d/.test(l))
    if (addrStart >= 0 && f.length >= addrStart + 5) {
      const parts = f.slice(addrStart, addrStart + 5)
      put(fields, FIELD_LABELS, 'registered_address', compactCjkAddress(parts.reverse().join('')), nnc1Name.page)
    }
  }

  // ---- NNC1 第 5 项：股本 ----
  if (nnc1Capital) {
    const f = filledLines(nnc1Capital.lines)
    const currencyIdx = f.findIndex((l) => /港元|HKD|港幣/i.test(l))
    const currency = currencyIdx >= 0 ? 'HKD' : null
    const shares = f.find((l) => /^\d{4,}$/.test(l))
    const capital = currencyIdx >= 0
      ? f.slice(currencyIdx + 1).find((l) => /^\d+(?:\.\d+)?$/.test(l))
      : null
    put(fields, FIELD_LABELS, 'registered_capital', capital, nnc1Capital.page)
    put(fields, FIELD_LABELS, 'currency', currency, nnc1Capital.page)
    put(extra, EXTRA_LABELS, 'share_count', shares, nnc1Capital.page)
  }

  // ---- NNC1 第 6 / 8A / 9 项：创办成员、首任董事、签署人 ----
  const founderName = nnc1Founder ? personName(filledLines(nnc1Founder.lines)) : null
  const directorName = nnc1Director ? personName(filledLines(nnc1Director.lines)) : null
  const signName = nnc1Statement ? personName(filledLines(nnc1Statement.lines)) : null
  put(fields, FIELD_LABELS, 'legal_rep', directorName || founderName || signName,
    (nnc1Director || nnc1Founder || nnc1Statement)?.page ?? 0)
  if (nnc1Statement) {
    const signDate = filledLines(nnc1Statement.lines).find((l) => /^\d{2}\/\d{2}\/\d{4}$/.test(l))
    put(extra, EXTRA_LABELS, 'nnc1_sign_date', toIsoDate(signDate), nnc1Statement.page)
  }

  // ---- NNC1 第 7B 项：法人团体公司秘书 ----
  if (nnc1Secretary) {
    const f = filledLines(nnc1Secretary.lines)
    const name = f.find((l, i) => i > 0 && /公司|有限|Limited/i.test(l))
    put(extra, EXTRA_LABELS, 'company_secretary', name, nnc1Secretary.page)
    put(extra, EXTRA_LABELS, 'secretary_br_no', f.find((l) => /^\d{8}$/.test(l)), nnc1Secretary.page)
    put(extra, EXTRA_LABELS, 'tcsp_licence_no', f.find((l) => /^TC\d+/i.test(l)), nnc1Secretary.page)
  }

  // ---- 固定值 / 缺失项 ----
  put(fields, FIELD_LABELS, 'region', 'hongkong', 0)
  put(fields, FIELD_LABELS, 'status', 'active', 0)
  if (!fields.tax_type) warnings.push('PDF 未提供税务状态，请在表单中人工选择（如「香港利得税-待报税」）。')
  if (!extra.contact_email) warnings.push('NNC1 第 4 项联络邮箱原件为空，需业务补全。')
  if (!extra.contact_phone) warnings.push('NNC1 第 4 项香港联络电话原件为空，需业务补全。')
  warnings.push('NNC1 第 2 项公司类别、IRBR1 3 年期选择均为勾选框，纯文本无法判定，已标为需人工复核。')
  warnings.push('P11 PI-NNC1 受保护资料页已整页跳过，未采集任何完整证件号码或通常住址。')

  // ---- 交叉校验 ----
  const code = fields.credit_code?.value
  const cert = extra.br_certificate_no?.value
  checks.push({
    label: 'CI 编号 = BR 证号前 8 位',
    ok: !!code && !!cert && cert.startsWith(code),
    detail: `CI=${code ?? '未读出'} / BR=${cert ?? '未读出'}`,
  })
  const d1 = fields.established_date?.value
  const d2 = extra.br_valid_from?.value
  const d3 = extra.nnc1_sign_date?.value
  const dateList = [d1, d2, d3].filter((d): d is string => !!d)
  checks.push({
    label: '成立日期 / BR 生效日 / NNC1 签署日一致',
    ok: dateList.length >= 2 && dateList.every((d) => d === dateList[0]),
    detail: dateList.length ? dateList.join(' / ') : '日期未读出',
  })
  const brZh = br ? brNames(br.lines).zh : null
  const nameList = [fields.company_name?.value, brZh, nnc1Zh].filter((n): n is string => !!n)
  checks.push({
    label: '公司名称在 CI / BR / NNC1 一致',
    ok: nameList.length >= 2 && new Set(nameList).size === 1,
    detail: nameList.join(' / '),
  })
  const people = [directorName, founderName, signName].filter((n): n is string => !!n)
  checks.push({
    label: '董事 / 创办成员 / 签署人一致',
    ok: people.length >= 2 && new Set(people).size === 1,
    detail: people.join(' / '),
  })
  const capOk = !!fields.registered_capital?.value && !!extra.share_count?.value
  checks.push({
    label: '已发行股本在 NNC1 第 5 项读出',
    ok: capOk,
    detail: `股本=${fields.registered_capital?.value ?? '未读出'} / 股数=${extra.share_count?.value ?? '未读出'}`,
  })

  return {
    fields,
    extra,
    sha256: meta.sha256,
    fileName: meta.fileName,
    fileSize: meta.fileSize,
    pageCount: meta.pageCount,
    parserVersion: PARSER_VERSION,
    warnings,
    checks,
    needsReview: checks.some((c) => !c.ok),
  }
}
