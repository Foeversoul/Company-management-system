// 环境变量读取（统一入口）
export const env = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '/api',
  appTitle: import.meta.env.VITE_APP_TITLE || '公司权限管理系统',
  isDev: import.meta.env.DEV,
  isProd: import.meta.env.PROD,
}
