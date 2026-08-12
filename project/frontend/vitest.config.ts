import { defineConfig, mergeConfig } from 'vitest/config'
import viteConfig from './vite.config'

// Vitest 配置：在 Vite 配置基础上叠加测试专属设置
// 说明：
// - environment: jsdom 提供 DOM API（组件测试）
// - globals: true 允许测试文件直接使用 describe/it/expect（无需逐个导入）
// - setupFiles: 加载 Element Plus 所需的浏览器 API polyfill
// - css: false 跳过样式编译，提升测试速度（不验证视觉样式）
export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: ['./tests/setup.ts'],
      css: false,
      // Element Plus 为 ESM 且内部直接 import 主题 CSS，需交由 Vite 转换
      //（否则 node_modules 中的 .css 会被 Node 原生解析报错）
      server: {
        deps: {
          inline: ['element-plus', '@element-plus/icons-vue'],
        },
      },
      // Element Plus 组件（el-table 等）在 jsdom 下渲染较慢，放宽单测超时
      testTimeout: 15000,
      include: ['tests/**/*.test.ts'],
      coverage: {
        provider: 'v8',
        reporter: ['text', 'html', 'lcov'],
        include: ['src/**/*.{ts,vue}'],
        exclude: ['src/main.ts', 'src/env.d.ts', 'src/**/*.d.ts'],
      },
    },
  }),
)
