import { vi } from 'vitest'

// ========== Element Plus 所需浏览器 API polyfill ==========
// jsdom 未实现以下 API，Element Plus 组件（el-table / el-select 等）初始化依赖它们

// ResizeObserver：el-table / el-autocomplete 等测量尺寸
if (!('ResizeObserver' in globalThis)) {
  class ResizeObserverMock {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  ;(globalThis as any).ResizeObserver = ResizeObserverMock
}

// IntersectionObserver：el-table 虚拟滚动 / 懒加载
if (!('IntersectionObserver' in globalThis)) {
  class IntersectionObserverMock {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  ;(globalThis as any).IntersectionObserver = IntersectionObserverMock
}

// matchMedia：Element Plus 暗色模式等媒体查询判断
if (!('matchMedia' in globalThis)) {
  Object.defineProperty(globalThis, 'matchMedia', {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  })
}

// Element Plus 的 ElMessage / ElMessageBox 依赖 transition，直接 stub 避免告警
vi.mock('element-plus', async (importOriginal) => {
  const actual = await importOriginal<typeof import('element-plus')>()
  return {
    ...actual,
    // 保留实际组件，仅将消息/弹窗调用替换为无副作用空实现
    ElMessage: {
      success: vi.fn(),
      warning: vi.fn(),
      error: vi.fn(),
      info: vi.fn(),
    },
    ElMessageBox: {
      confirm: vi.fn(),
      alert: vi.fn(),
      prompt: vi.fn(),
    },
  }
})
