import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAuth } from '@/composables/useAuth'
import { useChatStore } from '@/stores/chat'
import { authApi } from '@/api/auth'

// 隔离路由与接口依赖
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {} }),
  // push 需返回 Promise（login 中调用 .catch），不能是裸 vi.fn()
  useRouter: () => ({ push: vi.fn(() => Promise.resolve()) }),
}))

vi.mock('@/api/auth', () => ({
  authApi: { login: vi.fn(), logout: vi.fn() },
}))

vi.mock('element-plus', () => ({
  ElMessage: { error: vi.fn(), success: vi.fn(), warning: vi.fn() },
}))

describe('useAuth 会话清理机制', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('登出后清空当前用户的对话会话数据', async () => {
    const chatStore = useChatStore()
    chatStore.addMessage('user', '残留的上一轮对话')
    chatStore.loading = true

    vi.mocked(authApi.logout).mockResolvedValue(undefined as any)
    const { logout } = useAuth()
    await logout()

    expect(chatStore.messages).toHaveLength(0)
    expect(chatStore.loading).toBe(false)
  })

  it('登录成功后重置对话状态，防止账号切换残留', async () => {
    const chatStore = useChatStore()
    chatStore.addMessage('user', '旧账号的对话')

    vi.mocked(authApi.login).mockResolvedValue({
      access_token: 'token-x',
      user_id: 9,
      username: 'newuser',
      real_name: '新用户',
      role_code: 'employee',
      role_name: '普通员工',
      permissions: [],
    } as any)
    const { login } = useAuth()
    const ok = await login('newuser', '123456')

    expect(ok).toBe(true)
    expect(chatStore.messages).toHaveLength(0)
  })
})
