import request from '@/utils/request'

export interface LoginParams {
  username: string
  password: string
}

export interface TokenResult {
  access_token: string
  token_type: string
  expires_in: number
}

export interface UserInfo {
  id: number
  username: string
  email?: string | null
  full_name?: string | null
  is_active: boolean
  is_superuser: boolean
  roles: Array<{
    id: number
    name: string
    description?: string | null
    permissions: Array<{ id: number; code: string; description?: string | null }>
  }>
}

export const login = (data: LoginParams) =>
  request.post<never, TokenResult>('/auth/login', data)

export const getMe = () => request.get<never, UserInfo>('/auth/me')

export const changePassword = (data: { old_password: string; new_password: string }) =>
  request.post<never, { detail: string }>('/auth/change-password', data)
