import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { storage } from '@/utils/storage'

// 用户状态：Token、角色、权限
export const useUserStore = defineStore('user', () => {
  const token = ref<string>(storage.get('token') || '')
  const userId = ref<number>(storage.get('user_id') || 0)
  const username = ref<string>(storage.get('username') || '')
  const realName = ref<string>(storage.get('real_name') || '')
  const roleCode = ref<string>(storage.get('role_code') || '')
  const roleName = ref<string>(storage.get('role_name') || '')
  const permissions = ref<string[]>(storage.get('permissions') || [])

  const isLogin = computed(() => !!token.value)
  const isBoss = computed(() => roleCode.value === 'boss')
  const isFinance = computed(() => roleCode.value === 'finance')
  const isEmployee = computed(() => roleCode.value === 'employee')

  /** 设置登录信息（登录成功后调用） */
  function setLoginInfo(data: {
    access_token: string
    user_id: number
    username: string
    real_name: string
    role_code: string
    role_name: string
    permissions: string[]
  }) {
    token.value = data.access_token
    userId.value = data.user_id
    username.value = data.username
    realName.value = data.real_name
    roleCode.value = data.role_code
    roleName.value = data.role_name
    permissions.value = data.permissions || []

    // 持久化到 LocalStorage
    storage.set('token', data.access_token)
    storage.set('user_id', data.user_id)
    storage.set('username', data.username)
    storage.set('real_name', data.real_name)
    storage.set('role_code', data.role_code)
    storage.set('role_name', data.role_name)
    storage.set('permissions', data.permissions || [])
  }

  /** 从 LocalStorage 恢复状态（页面刷新后） */
  function initFromStorage() {
    token.value = storage.get('token') || ''
    userId.value = storage.get('user_id') || 0
    username.value = storage.get('username') || ''
    realName.value = storage.get('real_name') || ''
    roleCode.value = storage.get('role_code') || ''
    roleName.value = storage.get('role_name') || ''
    permissions.value = storage.get('permissions') || []
  }

  /** 登出：清空状态与本地存储 */
  function logout() {
    token.value = ''
    userId.value = 0
    username.value = ''
    realName.value = ''
    roleCode.value = ''
    roleName.value = ''
    permissions.value = []
    storage.remove('token')
    storage.remove('user_id')
    storage.remove('username')
    storage.remove('real_name')
    storage.remove('role_code')
    storage.remove('role_name')
    storage.remove('permissions')
  }

  /** 判断是否拥有某权限 */
  function hasPermission(code: string): boolean {
    if (isBoss.value) return true
    return permissions.value.includes(code)
  }

  // 权限静默刷新节流：60 秒内最多请求一次 /auth/me
  let lastRefreshAt = 0
  const REFRESH_INTERVAL = 60_000

  /** 静默刷新最新角色与权限（角色权限配置变更后无需重新登录即生效） */
  async function refreshPermissions(force = false): Promise<void> {
    const now = Date.now()
    if (!force && now - lastRefreshAt < REFRESH_INTERVAL) return
    try {
      const { authApi } = await import('@/api/auth')
      const data = await authApi.getCurrentUser() as any
      if (!data || !data.role_code) return
      roleCode.value = data.role_code
      roleName.value = data.role_name || roleName.value
      permissions.value = data.permissions || []
      storage.set('role_code', roleCode.value)
      storage.set('role_name', roleName.value)
      storage.set('permissions', permissions.value)
      lastRefreshAt = Date.now()
    } catch {
      // 静默失败：网络异常或会话失效时不阻塞路由跳转
    }
  }

  return {
    token, userId, username, realName, roleCode, roleName, permissions,
    isLogin, isBoss, isFinance, isEmployee,
    setLoginInfo, initFromStorage, logout, hasPermission, refreshPermissions,
  }
})
