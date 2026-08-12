import type { Router } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { storage } from '@/utils/storage'

/**
 * 全局前置守卫
 * 1. 校验 LocalStorage 中 Token 有效性，无 Token 强制跳转 /login
 * 2. 解析 Token 中的角色与权限列表，匹配路由 meta.permission
 * 3. 无权限则重定向 403
 */
export function setupRouterGuards(router: Router) {
  router.beforeEach((to, from, next) => {
    // 设置页面标题
    document.title = (to.meta.title as string) || '公司权限管理系统'

    const token = storage.get('token')
    const userStore = useUserStore()

    // 公开页面直接放行
    if (to.meta.public) {
      // 已登录用户访问登录页则重定向到首页
      if (to.name === 'Login' && token) {
        next({ path: '/' })
        return
      }
      next()
      return
    }

    // 无 Token 跳转登录
    if (!token) {
      next({ path: '/login', query: { redirect: to.fullPath } })
      return
    }

    // 初始化用户信息（刷新页面后 store 丢失）
    if (!userStore.roleCode) {
      userStore.initFromStorage()
    }

    // 静默刷新最新角色与权限：角色权限配置变更后无需重新登录即可生效
    // （60 秒节流，fire-and-forget 不阻塞路由跳转）
    userStore.refreshPermissions()

    // 路由级权限校验
    const requiredRoles = to.meta.permission as string[] | undefined
    if (requiredRoles && requiredRoles.length > 0) {
      if (!requiredRoles.includes(userStore.roleCode)) {
        next({ path: '/403' })
        return
      }
    }

    next()
  })
}
