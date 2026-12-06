/**
 * 侧边栏一级分组元数据（唯一需要手写的地方：只有分组本身，不含任何菜单项）。
 *
 * 菜单项由路由表自动生成 —— 新增页面只改 router/index.ts 的 meta.menuGroup，
 * 这里不需要动；只有「新开一个一级分组」时才在这里加一行。
 */
export interface MenuGroupMeta {
  /** 分组名，必须与路由 meta.menuGroup 完全一致 */
  title: string
  /** 一级图标栏的图标（Element Plus 图标名） */
  icon: string
  /** 该分组页面自带内嵌导航：左侧只做一级入口直达，不弹二级面板 */
  hidePanel?: boolean
  /** 二级分组（如财务的往来管理/账簿/财务设置）的固定展示顺序 */
  subGroups?: string[]
}

export const MENU_GROUPS: MenuGroupMeta[] = [
  { title: '财务', icon: 'Money', subGroups: ['财务设置'] },
  { title: '设置', icon: 'Setting' },
  { title: '紫鸟信息', icon: 'Connection' },
]
