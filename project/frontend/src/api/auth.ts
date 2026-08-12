import { get, post } from './request'

// 认证接口
export const authApi = {
  /** 登录 */
  login(username: string, password: string) {
    return post('/v1/auth/login', { username, password })
  },
  /** 登出 */
  logout() {
    return post('/v1/auth/logout')
  },
  /** 获取当前用户信息 */
  getCurrentUser() {
    return get('/v1/auth/me')
  },
}
