import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useUserStore } from '@/stores/user'

describe('user store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
  })

  const loginData = {
    access_token: 'token-123',
    user_id: 1,
    username: 'boss',
    real_name: '老板',
    role_code: 'boss',
    role_name: '老板',
    permissions: ['user:list', 'user:create'],
  }

  it('初始状态未登录', () => {
    const store = useUserStore()
    expect(store.isLogin).toBe(false)
    expect(store.isBoss).toBe(false)
  })

  it('setLoginInfo 写入状态并持久化', () => {
    const store = useUserStore()
    store.setLoginInfo(loginData)
    expect(store.token).toBe('token-123')
    expect(store.isLogin).toBe(true)
    expect(store.isBoss).toBe(true)
    expect(localStorage.getItem('token')).toBe('token-123')
    expect(JSON.parse(localStorage.getItem('permissions') || '[]')).toEqual(
      loginData.permissions,
    )
  })

  it('角色判定 computed 正确', () => {
    const store = useUserStore()
    store.setLoginInfo({ ...loginData, role_code: 'finance' })
    expect(store.isFinance).toBe(true)
    expect(store.isBoss).toBe(false)
    expect(store.isEmployee).toBe(false)
  })

  it('logout 清空状态与存储', () => {
    const store = useUserStore()
    store.setLoginInfo(loginData)
    store.logout()
    expect(store.isLogin).toBe(false)
    expect(store.token).toBe('')
    expect(store.permissions).toEqual([])
    expect(localStorage.getItem('token')).toBeNull()
  })

  it('hasPermission：boss 拥有全部权限', () => {
    const store = useUserStore()
    store.setLoginInfo(loginData) // boss
    expect(store.hasPermission('anything')).toBe(true)
  })

  it('hasPermission：普通角色仅包含在权限列表内', () => {
    const store = useUserStore()
    store.setLoginInfo({ ...loginData, role_code: 'employee', permissions: ['salary:view'] })
    expect(store.hasPermission('salary:view')).toBe(true)
    expect(store.hasPermission('salary:edit')).toBe(false)
  })

  it('initFromStorage 从 LocalStorage 恢复', () => {
    const store = useUserStore()
    store.setLoginInfo(loginData)
    // 模拟刷新：重新创建实例并恢复
    setActivePinia(createPinia())
    const newStore = useUserStore()
    newStore.initFromStorage()
    expect(newStore.token).toBe('token-123')
    expect(newStore.username).toBe('boss')
  })
})
