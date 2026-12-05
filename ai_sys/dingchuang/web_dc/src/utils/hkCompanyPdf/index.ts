import { bytesToHex } from '@noble/hashes/utils'
import { sha256 } from '@noble/hashes/sha256'
import { extractCompanyDraft } from './extract'
import type { CompanyDraft, PageText } from './types'

/**
 * 方案 A 入口：PDF 只在浏览器内存里打开，绝不上传到服务器。
 *
 * 解析引擎用 MuPDF WASM（不是 pdfjs-dist）——实测公司注册处的 NNC1 表格
 * 把填写值放在 pdfjs 无法解码的字体层里，pdfjs 只能读出空白模板；
 * MuPDF 能完整读出填写值且正确映射「萬峯 / 香港」等字。
 *
 * 硬约束：解析一结束，PDF 字节、页面文本、File 引用全部释放；
 * 只有「字段值 + sha256 + 来源页码」留在返回值里。
 */

let mupdfPromise: Promise<any> | null = null

async function loadMupdf(): Promise<any> {
  if (!mupdfPromise) {
    // Vite 会把 mupdf.js 里的 new URL('mupdf-wasm.wasm', import.meta.url)
    // 重写成带 hash 的 /assets/ 资源路径，因此不需要手动指定 wasm 位置，
    // 也不需要把 wasm 复制进 public（避免 dist 里出现两份 10MB 副本）。
    mupdfPromise = (async () => (await import('mupdf')) as any)()
  }
  return mupdfPromise
}

/** 受保护资料页：法定不供公众查阅，整页文本读完即丢。 */
function isProtectedPage(text: string): boolean {
  // 注意：NNC1 第 9 项陈述书页也会出现「PI-NNC1 頁不會供公眾查閱」，
  // 不能据此判定为受保护页，否则会漏掉签署日期与签署人。
  return (
    /PI-NNC1/i.test(text) &&
    /受保護資料|Protected Information|公眾紀錄不會顯示此頁|This page will not be shown on the public record/i.test(text)
  )
}

export async function parseHkCompanyPdf(file: File): Promise<CompanyDraft> {
  let doc: any = null
  let bytes: Uint8Array | null = null
  try {
    const buf = await file.arrayBuffer()
    bytes = new Uint8Array(buf)
    // ERP 站点是 HTTP（非安全上下文），window.crypto.subtle 不可用，用纯 JS sha256。
    const hash = bytesToHex(sha256(bytes))

    const mupdf = await loadMupdf()
    doc = mupdf.Document.openDocument(bytes, 'application/pdf')
    const pageCount: number = doc.countPages()
    const pages: PageText[] = []
    let sawText = false

    for (let i = 0; i < pageCount; i += 1) {
      const page = doc.loadPage(i)
      let text = ''
      let st: any = null
      try {
        st = page.toStructuredText({})
        text = st.asText()
      } finally {
        try { st?.destroy?.() } catch { /* 释放失败不阻断 */ }
        try { page?.destroy?.() } catch { /* 释放失败不阻断 */ }
      }
      if (text.trim()) sawText = true
      // P11：不进入 pages、不进 draft、不进日志；局部变量出块即失效。
      if (isProtectedPage(text)) {
        text = ''
        continue
      }
      pages.push({ page: i + 1, text })
    }

    if (!sawText) {
      throw new Error('SCANNED_PDF')
    }

    const draft = extractCompanyDraft(pages, {
      sha256: hash,
      fileName: file.name,
      fileSize: file.size,
      pageCount,
    })

    // 指纹由弹窗提交到专用列 source_doc_sha256，不再占用 remark。
    // remark 留给用户自由填写；导入时间由服务端 source_doc_imported_at 记录。
    return draft
  } finally {
    // 不依赖用户点取消：成功、失败、异常都走同一套清理。
    try { doc?.destroy?.() } catch { /* ignore */ }
    doc = null
    bytes = null
  }
}

export { FIELD_LABELS, EXTRA_LABELS, PARSER_VERSION } from './extract'
