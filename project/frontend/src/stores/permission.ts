import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useUserStore } from './user'

// 权限状态：路由权限 + 按钮权限
export const usePermissionStore = defineStore('permission', () => {
  const userStore = useUserStore()
  const dynamicRoutes = ref<any[]>([])

  /** 判断按钮级权限 */
  function hasPermission(roles: string[]): boolean {
    if (!roles || roles.length === 0) return true
    return roles.includes(userStore.roleCode)
  }

  /** 判断权限码权限 */
  function hasPermissionCode(code: string): boolean {
    return userStore.hasPermission(code)
  }

  /** 生成动态路由（按角色过滤） */
  function generateRoutes(routes: any[]): any[] {
    const accessible = routes.filter((route) => {
      const required = route.meta?.permission
      if (!required || required.length === 0) return true
      return required.includes(userStore.roleCode)
    })
    dynamicRoutes.value = accessible
    return accessible
  }

  return { dynamicRoutes, hasPermission, hasPermissionCode, generateRoutes }
})
