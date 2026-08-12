// 权限类型定义
// 内置角色为稳定标识；系统支持自定义角色（如 hr），故放宽为 string
export type RoleCode = string

export interface Permission {
  id: number
  permission_code: string
  permission_name: string
  route_path: string
  method: 'GET' | 'POST' | 'PUT' | 'DELETE'
}

export interface Role {
  id: number
  role_code: RoleCode
  role_name: string
  description: string | null
}

/** 角色列表项（含权限状态与用户数） */
export interface RoleListItem extends Role {
  permission_count: number
  user_count: number
}

// 路由 meta 扩展
declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    permission?: string[]
    public?: boolean
    hidden?: boolean
    icon?: string
  }
}
