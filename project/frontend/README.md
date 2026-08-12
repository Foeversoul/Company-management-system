# 前端服务 - Vue3

基于 Vue3 + Vite + TypeScript + Element Plus 的公司权限管理系统前端。

## 技术栈

- Vue 3.4（组合式 API）
- Vite 5（构建工具）
- TypeScript 5（类型安全）
- Element Plus 2.7（UI 组件库）
- Pinia（状态管理）
- Vue Router 4（路由 + 权限守卫）

## 目录结构

```
frontend/
├── src/
│   ├── main.ts              # 应用入口
│   ├── App.vue              # 根组件
│   ├── router/              # 路由（含权限守卫）
│   ├── stores/              # Pinia 状态管理
│   ├── api/                 # API 接口封装
│   ├── components/          # 通用组件
│   │   ├── layout/          # 布局组件
│   │   ├── chat/            # 对话组件
│   │   ├── common/          # 通用组件
│   │   └── auth/            # 权限组件
│   ├── views/               # 页面视图
│   ├── directives/          # 自定义指令（v-permission）
│   ├── composables/         # 组合式函数
│   ├── utils/               # 工具函数
│   ├── types/               # 类型定义
│   └── config/              # 配置
├── vite.config.ts
├── vitest.config.ts        # 测试配置（jsdom 环境 + v8 覆盖率）
├── tests/
│   ├── setup.ts            # 测试 polyfill（ResizeObserver / matchMedia / ElMessage mock）
│   └── unit/               # 单元测试（组件 / Store / composable / 工具）
├── package.json
└── Dockerfile
```

## 单元测试（Vitest）

```powershell
npm install          # 安装依赖（含 vitest 相关 devDependencies）
npm test             # 单次运行全部测试（CI 推荐）
npm run test:watch   # 监听模式
npm run test:coverage # 覆盖率报告（text + html + lcov，输出至 coverage/）
npm run test:report  # 生成 JUnit XML 报告（test-results/junit.xml，CI 可集成）
```

- 环境：vitest + jsdom + @vue/test-utils，配置见 `vitest.config.ts`。
- Element Plus 组件自动导入与真实组件渲染；消息提示（ElMessage）在 `tests/setup.ts` 中全局 mock。
- 无 Node 环境时可在 Docker 中运行：
  `docker run --rm -v <frontend目录>:/app -w /app node:18-alpine sh -c "npm install && npm test"`

## 快速启动

```powershell
# 安装依赖
npm install

# 启动开发服务器（http://localhost:5173）
npm run dev

# 生产构建
npm run build

# 预览生产构建
npm run preview
```

## 权限控制

1. **路由级守卫**：`router/guards.ts` 校验 Token 与路由 meta.permission
2. **按钮级权限**：`v-permission` 指令或 `<PermissionButton>` 组件
3. **数据级权限**：由后端强制过滤，前端不传 user_id 绕过

## AI 对话特性

- SSE 流式输出（`composables/useStream.ts`）
- 结构化结果表格渲染（`components/chat/StructResultTable.vue`）
- 骨架屏加载态
- 输入防抖
