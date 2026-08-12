// 用户类型定义
export interface UserInfo {
  id: number
  username: string
  real_name: string
  department: string | null
  role_id: number
  status: number
}

export interface LoginResult {
  access_token: string
  token_type: string
  user_id: number
  username: string
  real_name: string
  role_code: string
  role_name: string
  permissions: string[]
}
