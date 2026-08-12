import axios, {
  type AxiosInstance,
  type InternalAxiosRequestConfig,
  type AxiosResponse,
  type AxiosRequestConfig,
} from 'axios'
import { ElMessage } from 'element-plus'
import { storage } from '@/utils/storage'
import { useChatStore } from '@/stores/chat'

// ========== 常量配置 ==========
const DEFAULT_TIMEOUT = 30000
const REDIRECT_STORAGE_KEY = 'redirect_after_login'
const LOGIN_PATH = '/login'
const REDIRECT_RESET_DELAY = 5000

// ========== 类型定义 ==========
// 后端统一响应结构
interface ApiResponse<T = any> {
  code: number
  message: string
  data: T
}

// 带业务错误码的请求配置
interface RequestConfig<D = any> extends AxiosRequestConfig<D> {
  /** 业务成功码，默认 0 */
  successCode?: number
}

// 自定义请求错误类：继承 Error，附加 HTTP 状态码和业务码
export class HttpRequestError extends Error {
  constructor(
    public message: string,
    public code?: number,
    public status?: number,
    public data?: unknown,
    public config?: AxiosRequestConfig,
  ) {
    super(message)
    this.name = 'HttpRequestError'
  }
}

// 401 重定向去重守卫：避免并发 401 时重复弹框与跳转
let isRedirecting = false

// axios 实例：统一请求拦截（加 Token）与响应拦截（错误处理）
// 注意：这里创建的实例仅用于内部逻辑，不直接导出其方法
const _axios: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  timeout: DEFAULT_TIMEOUT,
  headers: { 'Content-Type': 'application/json' },
})

// 请求拦截器：注入 Token
_axios.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = storage.get<string>('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error),
)

// 响应拦截器：统一处理 HTTP 错误与业务错误码
_axios.interceptors.response.use(
  (response: AxiosResponse) => {
    // 跳过非 JSON 响应（如文件下载 Blob、SSE 流）
    const contentType = (response.headers?.['content-type'] as string) || ''
    if (!contentType.includes('application/json')) {
      return response
    }

    const body = response.data as ApiResponse
    const successCode = (response.config as RequestConfig).successCode ?? 0

    if (body?.code === successCode) {
      return body.data
    }

    // 业务错误：抛出结构化的 HttpRequestError
    const errMsg = body?.message || '请求失败'
    ElMessage.error(errMsg)
    throw new HttpRequestError(errMsg, body?.code, undefined, body?.data, response.config)
  },
  (error: any) => {
    // 超时检测：axios 超时会抛出 ECONNABORTED
    if (error.code === 'ECONNABORTED') {
      const msg = '请求超时，请稍后重试'
      ElMessage.error(msg)
      return Promise.reject(new HttpRequestError(msg, undefined, undefined, undefined, error.config))
    }

    if (error.response) {
      const { status, data } = error.response
      const message = data?.message || '请求失败'

      switch (status) {
        case 401:
          if (!isRedirecting) {
            isRedirecting = true
            ElMessage.error('登录已过期，请重新登录')
            storage.remove('token')
            // 会话隔离：会话超时同样清除对话状态，
            // 避免重新登录的下一位用户看到残留的对话内容
            try {
              useChatStore().reset()
            } catch {
              // Pinia 尚未初始化（如首屏请求即 401）时忽略
            }
            // 保存当前路径，登录成功后回跳（环境安全检查）
            if (typeof window !== 'undefined') {
              const redirect = window.location.hash || window.location.pathname
              if (typeof sessionStorage !== 'undefined') {
                sessionStorage.setItem(REDIRECT_STORAGE_KEY, redirect)
              }
              // 使用 replace 而非 href 赋值，避免某些浏览器的兼容性问题
              window.location.replace(LOGIN_PATH)
            }
            // 延迟重置，防止同一请求链上的后续请求误判
            setTimeout(() => { isRedirecting = false }, REDIRECT_RESET_DELAY)
          }
          break
        case 403:
          ElMessage.error(message || '权限不足')
          break
        case 429:
          ElMessage.error('请求过于频繁，请稍后再试')
          break
        case 500:
        case 502:
        case 503:
        case 504:
          ElMessage.error('服务器开小差了，请稍后重试')
          break
        default:
          ElMessage.error(message)
      }

      return Promise.reject(
        new HttpRequestError(message, undefined, status, data, error.config)
      )
    }

    // 无响应：网络异常
    const netMsg = '网络连接异常，请检查网络'
    ElMessage.error(netMsg)
    return Promise.reject(
      new HttpRequestError(netMsg, undefined, undefined, undefined, error.config)
    )
  },
)

// ========== 类型安全的 API 封装 ==========

/**
 * 带泛型的请求封装，返回 Promise<T>（T 为实际数据类型）。
 * 响应拦截器已将 ApiResponse.data 解包，因此调用方直接获得业务数据类型。
 */
export function get<T = any>(url: string, config?: RequestConfig): Promise<T> {
  return _axios.get(url, config) as Promise<T>
}

export function post<T = any>(url: string, data?: any, config?: RequestConfig): Promise<T> {
  return _axios.post(url, data, config) as Promise<T>
}

export function put<T = any>(url: string, data?: any, config?: RequestConfig): Promise<T> {
  return _axios.put(url, data, config) as Promise<T>
}

export function del<T = any>(url: string, config?: RequestConfig): Promise<T> {
  return _axios.delete(url, config) as Promise<T>
}

export default _axios
