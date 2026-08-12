import { get, post, put, del } from './request'
import type { Permission, RoleListItem } from '@/types/permission'

// 角色管理接口
export const roleApi = {
  /** 角色列表（含权限数量与用户数量） */
  list: () => get<RoleListItem[]>('/v1/roles'),
  /** 创建角色 */
  create: (data: { role_code: string; role_name: string; description?: string | null }) =>
    post('/v1/roles', data),
  /** 修改角色基本信息（角色编码为稳定标识，不可修改） */
  update: (roleId: number, data: { role_name: string; description?: string | null }) =>
    put(`/v1/roles/${roleId}`, data),
  /** 删除角色 */
  remove: (roleId: number) => del(`/v1/roles/${roleId}`),
  /** 全部权限列表（供角色分配时勾选） */
  listPermissions: () => get<Permission[]>('/v1/roles/permissions'),
  /** 查询角色当前权限 */
  getPermissions: (roleId: number) => get<Permission[]>(`/v1/roles/${roleId}/permissions`),
  /** 为角色分配权限（全量替换） */
  assign: (roleId: number, permissionIds: number[]) =>
    post('/v1/roles/permissions', { role_id: roleId, permission_ids: permissionIds }),
}
