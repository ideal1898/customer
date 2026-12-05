import { useUserStore } from '@/store/user'

/** 当前用户是否拥有某权限码（超管始终放行） */
export function hasPermission(code: string): boolean {
  const store = useUserStore()
  const info = store.userInfo
  if (!info) return false
  if (info.is_superuser) return true
  return (info.roles || []).some((role) =>
    (role.permissions || []).some((p) => p.code === code),
  )
}

/** 当前用户是否拥有某模块下任一权限码 */
export function hasAnyPermission(prefix: string): boolean {
  const store = useUserStore()
  const info = store.userInfo
  if (!info) return false
  if (info.is_superuser) return true
  return (info.roles || []).some((role) =>
    (role.permissions || []).some((p) => p.code.startsWith(prefix)),
  )
}
