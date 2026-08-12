// 菜单配置：按角色过滤侧边栏菜单项
export interface MenuItem {
  path: string
  title: string
  icon: string
  permission?: string[]  // 所需角色，为空则所有人可见
}

export const menuItems: MenuItem[] = [
  { path: '/chat', title: 'AI 对话', icon: 'ChatDotRound' },
  { path: '/salary', title: '工资查询', icon: 'Money' },
  { path: '/announcement', title: '公告中心', icon: 'Bell' },
  { path: '/users', title: '用户管理', icon: 'User', permission: ['boss'] },
  { path: '/roles', title: '角色权限', icon: 'Lock', permission: ['boss'] },
  { path: '/audit', title: '审计日志', icon: 'Document', permission: ['boss'] },
  { path: '/logs', title: '系统日志', icon: 'Tickets', permission: ['boss'] },
  { path: '/ai-service', title: 'AI 服务管理', icon: 'Connection', permission: ['boss'] },
]
