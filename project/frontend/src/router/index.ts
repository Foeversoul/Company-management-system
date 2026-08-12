import { createRouter, createWebHistory } from 'vue-router'
import { routes } from './routes'
import { setupRouterGuards } from './guards'

// 创建路由实例：history 模式，懒加载
const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

// 路由懒加载 chunk 加载失败：通常是部署后旧 chunk 被清理、客户端仍持旧入口，
// 自动刷新一次即可获取最新资源（配合 nginx 对 index.html 的 no-cache）
router.onError((error) => {
  if (/Failed to fetch dynamically imported module|ChunkLoadError/i.test(String(error.message))) {
    window.location.reload()
  }
})

// 注册全局前置守卫（Token 校验 + 权限校验）
setupRouterGuards(router)

export default router
