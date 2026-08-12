import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { chatApi } from '@/api/chat'
import ChatHistoryDrawer from '@/components/chat/ChatHistoryDrawer.vue'
import type { HistoryItem } from '@/types/chat'

// 隔离 API 依赖，聚焦组件交互逻辑
vi.mock('@/api/chat', () => ({
  chatApi: { getHistory: vi.fn() },
}))

const items: HistoryItem[] = [
  {
    id: 1, session_id: 'sess_a', role: 'user', content: '我的工资是多少',
    model_type: null, consume_time: null, fallback_used: false,
    created_at: '2026-08-11T10:00:00',
  },
  {
    id: 2, session_id: 'sess_a', role: 'assistant', content: '您好，您的月薪为 8000 元。',
    model_type: 'rag', consume_time: 350, fallback_used: false,
    created_at: '2026-08-11T10:00:01',
  },
]

// el-drawer / el-table 属于重组件，用轻量 stub 聚焦逻辑验证
const stubs = {
  elDrawer: {
    props: ['modelValue'],
    template: '<div class="drawer-stub"><slot /></div>',
  },
  elTable: {
    props: ['data'],
    template: '<div class="table-stub" :data-count="data.length"><slot /><slot name="default" /></div>',
  },
  elTableColumn: { template: '<div class="table-col-stub" />' },
  elDatePicker: { template: '<div class="date-picker-stub" />' },
  elButton: { template: '<button class="btn-stub"><slot /></button>' },
  elTag: { template: '<span class="tag-stub"><slot /></span>' },
  elPagination: { template: '<div class="pagination-stub" />' },
  elEmpty: { template: '<div class="empty-stub" />' },
}

function mountDrawer(modelValue = true) {
  const wrapper = mount(ChatHistoryDrawer, {
    props: { modelValue },
    global: { stubs },
  })
  // script setup 内部绑定不暴露到组件公共类型，测试中强制断言访问
  const vm = wrapper.vm as unknown as {
    dateRange: [Date, Date] | null
    loadHistory: () => Promise<void>
    handleReset: () => void
  }
  return { wrapper, vm }
}

describe('ChatHistoryDrawer（对话历史记录抽屉）', () => {
  it('打开抽屉时加载历史记录并渲染分页数据', async () => {
    vi.mocked(chatApi.getHistory).mockResolvedValue({
      total: 2, page: 1, page_size: 10, items,
    })

    const { wrapper } = mountDrawer()
    await flushPromises()

    // 打开即拉取最近 24 小时记录（不传时间参数走后端默认窗口）
    expect(chatApi.getHistory).toHaveBeenCalledWith({ page: 1, page_size: 10 })
    // 渲染出表格数据（2 条记录传给 el-table）
    expect(wrapper.find('.table-stub').attributes('data-count')).toBe('2')
  })

  it('选择时间段后重新查询并携带精确时间参数', async () => {
    vi.mocked(chatApi.getHistory).mockResolvedValue({
      total: 1, page: 1, page_size: 10, items: [items[0]],
    })

    const { vm } = mountDrawer()
    await flushPromises()

    // 设置时间范围后触发加载
    vm.dateRange = [
      new Date('2026-08-10T00:00:00'),
      new Date('2026-08-11T23:59:59'),
    ]
    vm.loadHistory()
    await flushPromises()

    const lastCall = vi.mocked(chatApi.getHistory).mock.calls.at(-1)?.[0]
    expect(lastCall?.start_time).toBe('2026-08-10T00:00:00')
    expect(lastCall?.end_time).toBe('2026-08-11T23:59:59')
  })

  it('重置筛选后清空时间范围并重新加载（走默认 24 小时窗口）', async () => {
    vi.mocked(chatApi.getHistory).mockResolvedValue({
      total: 2, page: 1, page_size: 10, items,
    })

    const { vm } = mountDrawer()
    await flushPromises()

    vm.dateRange = [
      new Date('2026-08-10T00:00:00'),
      new Date('2026-08-11T23:59:59'),
    ]
    vm.handleReset()
    await flushPromises()

    expect(vm.dateRange).toBeNull()
    const lastCall = vi.mocked(chatApi.getHistory).mock.calls.at(-1)?.[0]
    expect(lastCall?.start_time).toBeUndefined()
    expect(lastCall?.end_time).toBeUndefined()
  })
})
