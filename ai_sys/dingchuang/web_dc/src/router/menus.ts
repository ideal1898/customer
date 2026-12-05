import type { RouteRecordRaw } from 'vue-router'

import { MENU_GROUPS } from './menu-groups'

export interface MenuChild {
  path: string
  title: string
  icon: string
}

export interface MenuGroup {
  group: string
  items: MenuChild[]
}

export interface MenuItem {
  /** 一级直达项（独立页面，或自带内嵌导航的分组）的跳转地址 */
  path?: string
  title: string
  icon: string
  children?: MenuChild[]
  /** 二级分组的写法，与 children 二选一 */
  groups?: MenuGroup[]
  /** 页面自带内嵌侧边栏时不弹二级面板，避免两套导航重复 */
  hidePanel?: boolean
}

interface Leaf {
  path: string
  title: string
  icon: string
  group?: string
  subGroup?: string
}

interface MetaLike {
  title?: string
  icon?: string
  hideInMenu?: boolean
  menuGroup?: string
  menuSubGroup?: string
}

function joinPath(parentPath: string, path: string): string {
  if (path.startsWith('/')) return path
  const base = parentPath.replace(/\/+$/, '')
  return `${base}/${path}`
}

/**
 * 扁平化布局的子路由，收集所有可进菜单的叶子页。
 * 父级 meta.menuGroup 会被子级继承 —— 「工具数据导入」这类有内嵌二级导航的模块
 * 只需在父路由上标一次分组，子页不用重复写。
 */
function collectLeaves(
  routes: readonly RouteRecordRaw[],
  parentPath: string,
  inheritedGroup: string | undefined,
  out: Leaf[],
): void {
  for (const route of routes) {
    const meta = (route.meta ?? {}) as MetaLike
    const fullPath = joinPath(parentPath, route.path)
    const group = meta.menuGroup ?? inheritedGroup

    if (route.children?.length) {
      collectLeaves(route.children, fullPath, group, out)
      continue
    }
    if (!meta.title || meta.hideInMenu) continue

    out.push({
      path: fullPath,
      title: meta.title,
      icon: meta.icon ?? '',
      group,
      subGroup: meta.menuSubGroup,
    })
  }
}

const toChild = (leaf: Leaf): MenuChild => ({
  path: leaf.path,
  title: leaf.title,
  icon: leaf.icon,
})

/** 一级分组下的全部叶子菜单（children 与 groups 两种写法都支持） */
export function leafMenus(item: MenuItem): MenuChild[] {
  if (item.groups?.length) return item.groups.flatMap((group) => group.items)
  return item.children ?? []
}

/**
 * 由路由表生成侧边栏菜单。
 * - meta.menuGroup 决定归哪个一级分组；不写 = 独立一级直达项（如首页）
 * - meta.menuSubGroup 决定组内二级分组（如财务的往来管理/账簿/财务设置）
 * - meta.hideInMenu 的页面不进菜单
 * 分组顺序/图标在 menu-groups.ts 维护，这里不含任何业务菜单硬编码。
 */
export function buildMenus(routes: readonly RouteRecordRaw[]): MenuItem[] {
  const layout = routes.find((route) => route.path === '/')
  if (!layout?.children) return []

  const leaves: Leaf[] = []
  collectLeaves(layout.children, '', undefined, leaves)

  const buckets = new Map<string, Leaf[]>()
  const standalone: MenuItem[] = []

  for (const leaf of leaves) {
    if (!leaf.group) {
      standalone.push({ path: leaf.path, title: leaf.title, icon: leaf.icon })
      continue
    }
    const list = buckets.get(leaf.group) ?? []
    list.push(leaf)
    buckets.set(leaf.group, list)
  }

  const menus: MenuItem[] = [...standalone]

  for (const group of MENU_GROUPS) {
    // 登记过的分组即使还没挂任何页面也照常渲染（占位目录，如「项目工作台」）
    const items = buckets.get(group.title) ?? []
    buckets.delete(group.title)

    const entry: MenuItem = { title: group.title, icon: group.icon }

    const declaredSubGroups = [
      ...(group.subGroups ?? []),
      ...items.map((item) => item.subGroup).filter((name): name is string => !!name),
    ]
    const subGroupNames = [...new Set(declaredSubGroups)].filter((name) =>
      items.some((item) => item.subGroup === name),
    )

    if (subGroupNames.length) {
      entry.groups = subGroupNames.map((name) => ({
        group: name,
        items: items.filter((item) => item.subGroup === name).map(toChild),
      }))
    } else if (items.length) {
      entry.children = items.map(toChild)
    }

    if (group.hidePanel && items.length) {
      entry.hidePanel = true
      entry.path = items[0].path
    }

    menus.push(entry)
  }

  // 兜底：路由里标了 menuGroup 但没在 MENU_GROUPS 登记时，按出现顺序补一个分组，
  // 宁可顺序不理想也不要整组菜单静默消失。
  for (const [title, items] of buckets) {
    menus.push({ title, icon: items[0].icon, children: items.map(toChild) })
  }

  return menus
}
