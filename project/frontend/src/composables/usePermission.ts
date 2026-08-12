import { useUserStore } from '@/stores/user'

// 权限判断组合式函数
export function usePermission() {
  const userStore = useUserStore()

  /** 判断是否拥有指定角色之一 */
  function hasRole(roles: string[]): boolean {
    if (!roles || roles.length === 0) return true
    return roles.includes(userStore.roleCode)
  }

  /** 判断是否拥有权限码 */
  function hasPermissionCode(code: string): boolean {
    return userStore.hasPermission(code)
  }

  return { hasRole, hasPermissionCode, isBoss: userStore.isBoss, isFinance: userStore.isFinance }
}
