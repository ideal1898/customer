import request from '@/utils/request'

// ---------- 设置 · 部门维护（审批流按部门主管派单的前提） ----------

export interface Department {
  id: number
  code: string
  name: string
  parent_id: number | null
  leader_user_id: number | null
  leader_name: string | null
  member_count: number
  sort: number
  is_active: boolean
  remark: string | null
  created_at: string | null
}

export interface DepartmentPayload {
  code: string
  name: string
  parent_id?: number | null
  leader_user_id?: number | null
  sort?: number
  is_active?: boolean
  remark?: string | null
}

export const listDepartments = () => request.get<never, Department[]>('/departments')

export const createDepartment = (data: DepartmentPayload) =>
  request.post<never, Department>('/departments', data)

export const updateDepartment = (id: number, data: Partial<DepartmentPayload>) =>
  request.patch<never, Department>(`/departments/${id}`, data)

export const deleteDepartment = (id: number) => request.delete<never, void>(`/departments/${id}`)
