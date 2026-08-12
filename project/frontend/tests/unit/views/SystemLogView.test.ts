import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import SystemLogView from '@/views/logs/SystemLogView.vue'
import { logApi } from '@/api/logs'

vi.mock('@/api/logs', () => ({
  logApi: {
    list: vi.fn(),
    stats: vi.fn(),
  },
}))

// 带类型的 mock 引用（运行时 vi.fn，类型为 MockedFunction）
const listMock = vi.mocked(logApi.list)

// 日志条目 mock（字段与 SystemLogItem 完整一致，供 type-check 校验）
const listPayload = {
  total: 100,
  page: 1,
  page_size: 20,
  items: [
    {
      id: 1,
      level: 'ERROR',
      module: 'app.services.chat_service',
      function: 'chat_stream',
      line: 88,
      request_id: 'abc12345',
      user_id: 3,
      message: '调用云端模型失败，超时',
      detail: 'Traceback (most recent call last):\nValueError: timeout',
      created_at: '2026-08-11T10:30:00',
    },
    {
      id: 2,
      level: 'WARNING',
      module: 'app.middlewares.audit_middleware',
      function: 'dispatch',
      line: 42,
      request_id: null,
      user_id: null,
      message: '审计写入失败',
      detail: null,
      created_at: '2026-08-11T11:00:00',
    },
  ],
}

// 统计 mock（by_level + by_hour）
const statsPayload = {
  by_level: { ERROR: 5, WARNING: 3, INFO: 10 },
  by_hour: [
    { hour: '2026-08-11 10:00', count: 4 },
    { hour: '2026-08-11 11:00', count: 2 },
  ],
}

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SystemLogView, {
    global: {
      plugins: [pinia],
      stubs: { Tickets: true },
    },
  })
}

// element-plus 按钮渲染为原生 <button>，按文本查找
function findButton(wrapper: ReturnType<typeof mountView>, text: string) {
  return wrapper.findAll('button').find((b) => b.text().includes(text))
}

// 按 placeholder 定位 el-input 原生 input
function findInput(wrapper: ReturnType<typeof mountView>, placeholder: string) {
  return wrapper.findAll('input').find((i) => i.attributes('placeholder') === placeholder)
}

describe('SystemLogView（系统日志）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(logApi.list).mockResolvedValue(listPayload as any)
    vi.mocked(logApi.stats).mockResolvedValue(statsPayload)
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('加载后渲染列表总数、级别与消息', async () => {
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('共 100 条')
    expect(wrapper.text()).toContain('ERROR')
    expect(wrapper.text()).toContain('WARNING')
    expect(wrapper.text()).toContain('调用云端模型失败，超时')
    expect(wrapper.text()).toContain('chat_stream:88')
  })

  it('渲染统计概览（级别数量）', async () => {
    const wrapper = mountView()
    await flushPromises()
    // 级别分布数字展示
    expect(wrapper.text()).toContain('5') // ERROR
    expect(wrapper.text()).toContain('3') // WARNING
  })

  it('关键词查询后携带筛选参数调用 list', async () => {
    const wrapper = mountView()
    await flushPromises()
    await findInput(wrapper, '消息/堆栈/函数')!.setValue('超时')
    await findButton(wrapper, '查询')!.trigger('click')
    await flushPromises()
    expect(logApi.list).toHaveBeenLastCalledWith(
      expect.objectContaining({ keyword: '超时', page: 1, page_size: 20 }),
    )
  })

  it('重置清空筛选条件并重新查询', async () => {
    const wrapper = mountView()
    await flushPromises()
    await findInput(wrapper, '消息/堆栈/函数')!.setValue('超时')
    await findButton(wrapper, '重置')!.trigger('click')
    await flushPromises()
    const lastCall = listMock.mock.calls.at(-1)![0] as Record<string, any>
    expect(lastCall.page).toBe(1)
    expect(lastCall.page_size).toBe(20)
    expect(lastCall.keyword).toBeUndefined() // 空筛选条件不携带 keyword
  })

  it('翻页触发分页查询', async () => {
    const wrapper = mountView()
    await flushPromises()
    const nextBtn = wrapper.findAll('.btn-next').find((b) => !b.attributes('disabled'))
    expect(nextBtn).toBeTruthy()
    await nextBtn!.trigger('click')
    await flushPromises()
    expect(logApi.list).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 2 }),
    )
  })

  it('点击行打开详情弹窗展示堆栈', async () => {
    const wrapper = mountView()
    await flushPromises()
    await wrapper.findAll('.el-table__row')[0].trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('日志详情')
    expect(wrapper.text()).toContain('ValueError: timeout')
  })
})
