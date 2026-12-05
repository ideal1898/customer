import * as XLSX from 'xlsx'

/** 导出列：key 用于取值，label 作为表头，width 为列宽（字符数） */
export interface ExportColumn {
  key: string
  label: string
  width?: number
}

/** 口径说明：一条「字段/主题 → 说明」 */
export interface ExportNote {
  label: string
  text: string
}

/** 单元格取值：number 保持数值类型（Excel 可计算），null/文本原样写入 */
export type CellGetter<T> = (row: T, key: string) => number | string | null | undefined

export interface ExportOptions<T> {
  /** 数据行（已按当前筛选 + 排序处理） */
  rows: T[]
  /** 当前可见列，顺序即导出顺序 */
  columns: ExportColumn[]
  /** 按列 key 取值 */
  getCell: CellGetter<T>
  /** 数据 sheet 名称 */
  sheetName: string
  /** 下载文件名（含 .xlsx） */
  fileName: string
  /** 附带的口径说明（可选，会单独成 sheet） */
  notes?: ExportNote[]
  /** 表头上方标题行（可选） */
  title?: string
}

const NUMBER_FORMAT = '#,##0.##'

/**
 * 生成并下载 xlsx：所见即所得地导出当前可见列与当前数据。
 * 数值列写为 number 并套千分位格式，null/'—' 写为文本沉底语义由数据本身决定。
 */
export function exportToXlsx<T>(options: ExportOptions<T>): void {
  const { rows, columns, getCell, sheetName, fileName, notes, title } = options

  const book = XLSX.utils.book_new()

  // ---- 数据 sheet ----
  const aoa: (number | string)[][] = []
  if (title) {
    aoa.push([title])
    // 合并标题行跨所有列
  }
  aoa.push(columns.map((col) => col.label))
  const columnIndices = new Set<number>()

  for (const row of rows) {
    const line: (number | string)[] = []
    columns.forEach((col, index) => {
      const raw = getCell(row, col.key)
      if (typeof raw === 'number' && Number.isFinite(raw)) {
        line.push(raw)
        columnIndices.add(index)
      } else {
        line.push(raw == null ? '—' : String(raw))
      }
    })
    aoa.push(line)
  }

  const sheet = XLSX.utils.aoa_to_sheet(aoa)

  // 列宽
  sheet['!cols'] = columns.map((col) => ({ wch: col.width ?? 14 }))

  // 标题行合并 + 样式
  if (title) {
    sheet['!merges'] = [{ s: { r: 0, c: 0 }, e: { r: 0, c: columns.length - 1 } }]
    const titleCell = sheet['A1']
    if (titleCell) {
      titleCell.s = {
        font: { bold: true, sz: 13 },
        alignment: { horizontal: 'left', vertical: 'center' },
      }
    }
    // 表头在数据区的行号 = 1
  }
  const headerRow = title ? 1 : 0

  // 表头加粗 + 底色，数值列套千分位
  columns.forEach((col, index) => {
    const addr = XLSX.utils.encode_cell({ r: headerRow, c: index })
    const cell = sheet[addr]
    if (cell) {
      cell.s = {
        font: { bold: true },
        fill: { fgColor: { rgb: 'EFF3F9' } },
        alignment: { horizontal: col.key === 'site' ? 'left' : 'right', vertical: 'center' },
      }
    }
  })
  if (columnIndices.size > 0) {
    for (let r = headerRow + 1; r < aoa.length; r++) {
      for (const c of columnIndices) {
        const addr = XLSX.utils.encode_cell({ r, c })
        const cell = sheet[addr]
        if (cell && cell.t === 'n') cell.z = NUMBER_FORMAT
      }
    }
  }
  // 冻结表头
  sheet['!freeze'] = { xSplit: 0, ySplit: headerRow + 1 }
  XLSX.utils.book_append_sheet(book, sheet, sheetName)

  // ---- 口径说明 sheet ----
  if (notes && notes.length > 0) {
    const noteAoa: (number | string)[][] = [['字段 / 主题', '口径说明']]
    notes.forEach((note) => noteAoa.push([note.label, note.text]))
    const noteSheet = XLSX.utils.aoa_to_sheet(noteAoa)
    noteSheet['!cols'] = [{ wch: 20 }, { wch: 90 }]
    const noteHeader = noteSheet['A1']
    if (noteHeader) noteHeader.s = { font: { bold: true } }
    if (noteSheet['B1']) noteSheet['B1'].s = { font: { bold: true } }
    // 说明长文本自动换行
    for (let r = 1; r < noteAoa.length; r++) {
      const cell = noteSheet[XLSX.utils.encode_cell({ r, c: 1 })]
      if (cell) cell.s = { alignment: { wrapText: true, vertical: 'top' } }
    }
    XLSX.utils.book_append_sheet(book, noteSheet, '口径说明')
  }

  XLSX.writeFile(book, fileName)
}

/** 生成带日期的文件名：前缀_YYYYMMDD.xlsx */
export function datedFileName(prefix: string): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  const date = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`
  return `${prefix}_${date}.xlsx`
}
