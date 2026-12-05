import request from '@/utils/request'

export interface PermissionItem {
  id: number
  code: string
  description?: string | null
  module_code?: string | null
  module_name?: string | null
  function_code?: string | null
  function_name?: string | null
  action?: string | null
  action_name?: string | null
  sort: number
}

export interface RoleItem {
  id: number
  name: string
  description?: string | null
  is_builtin: boolean
  sort: number
  permissions: PermissionItem[]
}

export interface RoleUserItem {
  id: number
  username: string
  full_name?: string | null
  phone?: string | null
  email?: string | null
  department_id?: number | null
  is_active: boolean
}

export interface PermissionTreeNode {
  code: string
  name: string
  type: 'module' | 'function'
  actions: PermissionItem[]
  children: PermissionTreeNode[]
}

export interface FieldDefinitionItem {
  id: number
  code: string
  name: string
  module_code?: string | null
  module_name?: string | null
  sort: number
  is_active: boolean
}

export interface RoleFieldPolicyItem {
  field_id: number
  scope: 'visible' | 'hidden' | 'own'
}

export interface DataScopeDefinitionItem {
  id: number
  code: string
  name: string
  description?: string | null
  sort: number
  is_active: boolean
}

export interface RoleDataPolicyItem {
  scope_id: number
  scope: 'all' | 'assigned'
  user_ids: number[]
  department_ids: number[]
}

export const listRoles = () => request.get<never, RoleItem[]>('/roles')

export const listPermissions = () => request.get<never, PermissionItem[]>('/roles/permissions/all')

export const createRole = (data: {
  name: string
  description?: string
  permission_ids?: number[]
}) => request.post<never, RoleItem>('/roles', data)

export const updateRole = (id: number, data: Record<string, unknown>) =>
  request.patch<never, RoleItem>(`/roles/${id}`, data)

export const duplicateRole = (id: number, data: { name: string; description?: string }) =>
  request.post<never, RoleItem>(`/roles/${id}/duplicate`, data)

export const deleteRole = (id: number) => request.delete(`/roles/${id}`)

// --- 角色用户 ---
export const listRoleUsers = (roleId: number) =>
  request.get<never, RoleUserItem[]>(`/roles/${roleId}/users`)

export const addRoleUsers = (roleId: number, userIds: number[]) =>
  request.post<never, RoleUserItem[]>(`/roles/${roleId}/users`, { user_ids: userIds })

export const removeRoleUsers = (roleId: number, userIds: number[]) =>
  request.post<never, RoleUserItem[]>(`/roles/${roleId}/users/remove`, { user_ids: userIds })

// --- 功能权限 ---
export const listPermissionTree = () =>
  request.get<never, PermissionTreeNode[]>('/roles/permission-tree')

export const listRolePermissions = (roleId: number) =>
  request.get<never, number[]>(`/roles/${roleId}/permissions`)

export const saveRolePermissions = (roleId: number, permissionIds: number[]) =>
  request.put<never, RoleItem>(`/roles/${roleId}/permissions`, { permission_ids: permissionIds })

// --- 字段权限 ---
export const listFieldDefinitions = () =>
  request.get<never, FieldDefinitionItem[]>('/roles/field-definitions')

export const listRoleFieldPolicies = (roleId: number) =>
  request.get<never, RoleFieldPolicyItem[]>(`/roles/${roleId}/field-policies`)

export const saveRoleFieldPolicies = (roleId: number, policies: RoleFieldPolicyItem[]) =>
  request.put<never, RoleFieldPolicyItem[]>(`/roles/${roleId}/field-policies`, { policies })

// --- 数据权限 ---
export const listDataScopes = () =>
  request.get<never, DataScopeDefinitionItem[]>('/roles/data-scopes')

export const listRoleDataPolicies = (roleId: number) =>
  request.get<never, RoleDataPolicyItem[]>(`/roles/${roleId}/data-policies`)

export const saveRoleDataPolicies = (roleId: number, policies: RoleDataPolicyItem[]) =>
  request.put<never, RoleDataPolicyItem[]>(`/roles/${roleId}/data-policies`, policies)
