import { useUserStore } from '@/stores/user'
import { useChatStore } from '@/stores/chat'
import { authApi } from '@/api/auth'
import { ElMessage } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'

// 认证逻辑组合式函数
export function useAuth() {
  const userStore = useUserStore()
  const chatStore = useChatStore()
  const router = useRouter()
  const route = useRoute()

  /** 登录 */
  async function login(username: string, password: string): Promise<boolean> {
    try {
      console.log('[useAuth] 开始登录请求...')
      const data: any = await authApi.login(username, password)
      console.log('[useAuth] 登录响应:', data)
      
      if (!data || !data.access_token) {
        ElMessage.error('登录响应异常')
        return false
      }
      
      userStore.setLoginInfo({
        access_token: data.access_token,
        user_id: data.user_id,
        username: data.username,
        real_name: data.real_name,
        role_code: data.role_code,
        role_name: data.role_name,
        permissions: data.permissions,
      })
      console.log('[useAuth] 用户信息已存储')

      // 会话隔离：切换用户前清空上一用户的对话状态，
      // 确保新用户看到的聊天界面只包含自己的会话
      chatStore.reset()
      
      // 回跳优先级：路由 query（路由守卫设置）> sessionStorage（401 场景设置）> 首页
      const redirect = (route.query.redirect as string)
        || sessionStorage.getItem('redirect_after_login')
        || '/'
      sessionStorage.removeItem('redirect_after_login')
      console.log('[useAuth] 跳转到:', redirect)
      
      router.push(redirect).catch(err => {
        console.error('[useAuth] 跳转失败:', err)
        ElMessage.error('页面跳转失败')
      })
      
      return true
    } catch (error: any) {
      console.error('[useAuth] 登录失败:', error)
      ElMessage.error(error?.message || '登录失败，请检查用户名和密码')
      return false
    }
  }

  /** 登出 */
  async function logout() {
    try {
      await authApi.logout()
    } finally {
      // 会话隔离：登出即清除当前用户对话会话数据，
      // 防止下一位登录用户看到残留的对话界面
      chatStore.reset()
      userStore.logout()
      router.push('/login')
    }
  }

  return { login, logout }
}
