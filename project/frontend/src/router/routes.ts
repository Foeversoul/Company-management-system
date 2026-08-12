import type { RouteRecordRaw } from 'vue-router'

// 路由表：meta.permission 标记所需角色，meta.title 用于面包屑
// 路由懒加载：首屏仅加载登录页
export const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/login/LoginView.vue'),
    meta: { title: '登录', public: true },
  },
  {
    path: '/',
    component: () => import('@/components/layout/AppLayout.vue'),
    redirect: '/chat',
    children: [
      {
        path: 'chat',
        name: 'Chat',
        component: () => import('@/views/chat/ChatView.vue'),
        meta: { title: 'AI 对话', icon: 'ChatDotRound' },
      },
      {
        path: 'result/:id',
        name: 'ResultDetail',
        component: () => import('@/views/result/ResultDetailView.vue'),
        meta: { title: '查询结果详情', hidden: true },
      },
      {
        path: 'users',
        name: 'UserList',
        component: () => import('@/views/user/UserListView.vue'),
        meta: { title: '用户管理', permission: ['boss'], icon: 'User' },
      },
      {
        path: 'roles',
        name: 'RoleList',
        component: () => import('@/views/role/RoleListView.vue'),
        meta: { title: '角色权限', permission: ['boss'], icon: 'Lock' },
      },
      {
        path: 'salary',
        name: 'SalaryList',
        component: () => import('@/views/salary/SalaryListView.vue'),
        meta: { title: '工资查询', icon: 'Money' },
      },
      {
        path: 'announcement',
        name: 'AnnouncementList',
        component: () => import('@/views/announcement/AnnouncementListView.vue'),
        meta: { title: '公告中心', icon: 'Bell' },
      },
      {
        path: 'audit',
        name: 'AuditLog',
        component: () => import('@/views/audit/AuditLogView.vue'),
        meta: { title: '审计日志', permission: ['boss'], icon: 'Document' },
      },
      {
        path: 'logs',
        name: 'SystemLog',
        component: () => import('@/views/logs/SystemLogView.vue'),
        meta: { title: '系统日志', permission: ['boss'], icon: 'Tickets' },
      },
      {
        path: 'ai-service',
        name: 'AiService',
        component: () => import('@/views/aiService/AiServiceView.vue'),
        meta: { title: 'AI 服务管理', permission: ['boss'], icon: 'Connection' },
      },
    ],
  },
  {
    path: '/403',
    name: 'Forbidden',
    component: () => import('@/views/error/ForbiddenView.vue'),
    meta: { title: '无权限', public: true },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/error/NotFoundView.vue'),
    meta: { title: '页面不存在', public: true },
  },
]
