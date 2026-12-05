import request from '@/utils/request'
import type { UserInfo } from './auth'

export interface DepartmentItem {
  id: number
  name: string
  code?: string | null
  parent_id?: number | null
  sort: number
}

export const listUsers = (params?: { skip?: number; limit?: number }) =>
  request.get<never, UserInfo[]>('/users', { params })

export const createUser = (data: {
  username: string
  password: string
  email?: string
  phone?: string
  full_name?: string
  department_id?: number
  role_ids?: number[]
}) => request.post<never, UserInfo>('/users', data)

export const updateUser = (id: number, data: Record<string, unknown>) =>
  request.patch<never, UserInfo>(`/users/${id}`, data)

export const deleteUser = (id: number) => request.delete(`/users/${id}`)

export const listDepartments = () => request.get<never, DepartmentItem[]>('/departments')
