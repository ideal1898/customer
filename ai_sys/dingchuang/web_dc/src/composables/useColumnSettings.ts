/**
 * 分析表格的「列设置」共用逻辑：列显隐 + 列顺序（拖拽）+ 排序依据，统一存 localStorage。
 * 纯前端状态；排序变更通过 onSortChange 回调交给调用方重新拉数据（服务端排序）。
 */
import { computed, ref } from 'vue'

export interface ColumnSettingDef {
  key: string
  label: string
}

export interface ColumnSettingItem extends ColumnSettingDef {
  visible: boolean
}

export interface SortPayload {
  sortBy: string | null
  sortOrder: 'asc' | 'desc' | null
}

interface PersistedSettings {
  v: 1
  columns: Array<{ key: string; visible: boolean }>
  sortBy: string | null
  sortOrder: 'asc' | 'desc'
}

export function useColumnSettings(options: {
  storageKey: string
  columns: ColumnSettingDef[]
  onSortChange?: (payload: SortPayload) => void
}) {
  const { storageKey, columns, onSortChange } = options
  const labelByKey: Record<string, string> = Object.fromEntries(
    columns.map((column) => [column.key, column.label]),
  )

  function defaults(): ColumnSettingItem[] {
    return columns.map((column) => ({ ...column, visible: true }))
  }

  function load(): {
    items: ColumnSettingItem[]
    sortBy: string | null
    sortOrder: 'asc' | 'desc'
  } {
    const fallback = { items: defaults(), sortBy: null, sortOrder: 'asc' as const }
    const raw = localStorage.getItem(storageKey)
    if (!raw) return fallback
    try {
      const parsed = JSON.parse(raw) as PersistedSettings
      if (!parsed || parsed.v !== 1 || !Array.isArray(parsed.columns)) return fallback

      // 按持久化顺序重建；只认登记过的 key，去重；缺失的列按默认顺序补到末尾
      const seen = new Set<string>()
      const items: ColumnSettingItem[] = []
      for (const item of parsed.columns) {
        if (
          item &&
          typeof item.key === 'string' &&
          labelByKey[item.key] !== undefined &&
          !seen.has(item.key)
        ) {
          items.push({
            key: item.key,
            label: labelByKey[item.key],
            visible: item.visible !== false,
          })
          seen.add(item.key)
        }
      }
      for (const column of columns) {
        if (!seen.has(column.key)) {
          items.push({ ...column, visible: true })
        }
      }

      const sortBy =
        typeof parsed.sortBy === 'string' && labelByKey[parsed.sortBy] !== undefined
          ? parsed.sortBy
          : null
      const sortOrder = parsed.sortOrder === 'desc' ? 'desc' : 'asc'
      return { items, sortBy, sortOrder }
    } catch {
      return fallback
    }
  }

  const loaded = load()
  const items = ref<ColumnSettingItem[]>(loaded.items)
  const sortBy = ref<string | null>(loaded.sortBy)
  const sortOrder = ref<'asc' | 'desc'>(loaded.sortOrder)

  function persist() {
    const data: PersistedSettings = {
      v: 1,
      columns: items.value.map((item) => ({ key: item.key, visible: item.visible })),
      sortBy: sortBy.value,
      sortOrder: sortOrder.value,
    }
    localStorage.setItem(storageKey, JSON.stringify(data))
  }

  const visibleColumns = computed(() =>
    items.value.filter((item) => item.visible).map((item) => item.key),
  )
  /** 按当前顺序排列的可见列（带 label），供表格 v-for 渲染 */
  const visibleItems = computed(() => items.value.filter((item) => item.visible))
  const visibleCount = computed(() => items.value.filter((item) => item.visible).length)

  function show(key: string) {
    return items.value.some((item) => item.key === key && item.visible)
  }

  /** 勾选/取消列；始终至少保留一列可见，避免空表 */
  function toggleColumn(key: string, checked: boolean) {
    if (!checked && visibleCount.value <= 1) return
    const item = items.value.find((column) => column.key === key)
    if (!item) return
    item.visible = checked
    persist()
  }

  /** 拖拽重排：把 from 位置的列移动到 to 位置 */
  function moveColumn(from: number, to: number) {
    if (
      from === to ||
      from < 0 ||
      to < 0 ||
      from >= items.value.length ||
      to >= items.value.length
    ) {
      return
    }
    const next = items.value.slice()
    const [moved] = next.splice(from, 1)
    next.splice(to, 0, moved)
    items.value = next
    persist()
  }

  /** 恢复默认：列顺序/显隐与排序都回到出厂状态 */
  function resetColumns() {
    items.value = defaults()
    sortBy.value = null
    sortOrder.value = 'asc'
    persist()
    onSortChange?.({ sortBy: null, sortOrder: null })
  }

  /** 变更排序依据；by=null 表示回到服务端默认顺序 */
  function setSort(by: string | null, order: 'asc' | 'desc') {
    sortBy.value = by
    sortOrder.value = order
    persist()
    onSortChange?.({ sortBy: by, sortOrder: by ? order : null })
  }

  /**
   * 外部（如 el-table 表头点击）产生的排序变更：只同步状态并持久化，
   * 不触发 onSortChange 回调——数据加载由调用方自己负责，避免重复请求或循环。
   */
  function syncSort(by: string | null, order: 'asc' | 'desc') {
    sortBy.value = by
    sortOrder.value = order
    persist()
  }

  return {
    items,
    visibleColumns,
    visibleItems,
    visibleCount,
    sortBy,
    sortOrder,
    show,
    toggleColumn,
    moveColumn,
    resetColumns,
    setSort,
    syncSort,
  }
}
