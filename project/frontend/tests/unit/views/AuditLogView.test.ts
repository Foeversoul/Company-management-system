import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import AuditLogView from '@/views/audit/AuditLogView.vue'
import { auditApi } from '@/api/audit'

vi.mock('@/api/audit', () => ({
  auditApi: {
    list: vi.fn(),
    listPermissionChecks: vi.fn(),
    exportLogs: vi.fn(),
  },
}))

// 审计日志条目 mock（字段与 AuditLogItem 完整一致，供 type-check 校验）
const listPayload = {
  total: 2,
  page: 1,
  page_size: 20,
  items: [
    {
      id: 1,
      user_id: 1,
      user_name: '李总',
      module: 'salary',
      operation_type: 'create',
      target_table: 'salaries',
      target_id: 5,
      detail: '新增工资记录：2026-08 员工#3',
      result: 'success',
      error_message: null,
      before_data: null,
      after_data: { salary_month: '2026-08', total: '9500.00' },
      ip_address: '127.0.0.1',
      operate_time: '2026-08-11T10:30:00',
    },
    {
      id: 2,
      user_id: 3,
      user_name: '张三',
      module: 'user',
      operation_type: 'delete',
      target_table: 'users',
      target_id: 9,
      detail: '删除用户 #9',
      result: 'failed',
      error_message: '禁止删除当前登录账号',
      before_data: { username: 'olduser' },
      after_data: null,
      ip_address: '10.0.0.1',
      operate_time: '2026-08-11T11:00:00',
    },
  ],
}

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(AuditLogView, {
    global: {
      plugins: [pinia],
      stubs: { Document: true, Download: true, Refresh: true },
    },
  })
}

// element-plus 按钮渲染为原生 <button>，按文本查找
function findButton(wrapper: ReturnType<typeof mountView>, text: string) {
  return wrapper.findAll('button').find((b) => b.text().includes(text))
}

describe('AuditLogView（审计日志）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(auditApi.list).mockResolvedValue(listPayload as any)
    vi.mocked(auditApi.listPermissionChecks).mockResolvedValue([])
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('加载后渲染列表总数与操作人姓名', async () => {
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('共 2 条')
    expect(wrapper.text()).toContain('李总')
    expect(wrapper.text()).toContain('张三')
  })

  it('操作类型/模块/结果显示中文标签', async () => {
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('新增') // create
    expect(wrapper.text()).toContain('删除') // delete
    expect(wrapper.text()).toContain('工资') // module salary
    expect(wrapper.text()).toContain('成功')
    expect(wrapper.text()).toContain('失败')
  })

  it('关键词筛选：输入后点击查询携带参数并重置页码', async () => {
    const wrapper = mountView()
    await flushPromises()
    const input = wrapper.find('input[placeholder="内容/原因/目标"]')
    await input.setValue('删除')
    await findButton(wrapper, '查询')!.trigger('click')
    await flushPromises()
    const callParams = vi.mocked(auditApi.list).mock.calls.at(-1)![0]
    expect(callParams.keyword).toBe('删除')
    expect(callParams.page).toBe(1)
  })

  it('点击重置清空筛选条件', async () => {
    const wrapper = mountView()
    await flushPromises()
    const input = wrapper.find('input[placeholder="内容/原因/目标"]')
    await input.setValue('工资')
    await findButton(wrapper, '重置')!.trigger('click')
    await flushPromises()
    const callParams = vi.mocked(auditApi.list).mock.calls.at(-1)![0]
    expect(callParams.keyword).toBeUndefined()
  })

  it('分页切换调用接口并携带 page', async () => {
    // 构造跨页数据使下一页按钮可用
    vi.mocked(auditApi.list).mockResolvedValue({ ...listPayload, total: 100 } as any)
    const wrapper = mountView()
    await flushPromises()
    const nextBtn = wrapper.find('.el-pagination .btn-next')
    await nextBtn.trigger('click')
    await flushPromises()
    const callParams = vi.mocked(auditApi.list).mock.calls.at(-1)![0]
    expect(callParams.page).toBe(2)
  })

  it('点击详情弹出弹窗并展示操作前后数据', async () => {
    const wrapper = mountView()
    await flushPromises()
    const detailBtns = wrapper.findAll('button').filter((b) => b.text().trim() === '详情')
    await detailBtns[0].trigger('click')
    await flushPromises()
    // 弹窗展示 before/after JSON
    expect(wrapper.text()).toContain('操作后数据')
    expect(wrapper.text()).toContain('salary_month')
  })

  it('导出 CSV 复用筛选条件并触发浏览器下载', async () => {
    const createObjectURL = vi.fn(() => 'blob:mock-url')
    vi.stubGlobal('URL', { ...URL, createObjectURL, revokeObjectURL: vi.fn() })
    vi.mocked(auditApi.exportLogs).mockResolvedValue({
      data: new Blob(['a,b,c'], { type: 'text/csv' }),
      headers: {},
    } as any)
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    const wrapper = mountView()
    await flushPromises()
    await findButton(wrapper, '导出 CSV')!.trigger('click')
    await flushPromises()
    const [format, params] = vi.mocked(auditApi.exportLogs).mock.calls[0]
    expect(format).toBe('csv')
    expect(params).not.toHaveProperty('page')
    expect(clickSpy).toHaveBeenCalled()
  })

  it('切换权限检查标签页加载权限日志', async () => {
    vi.mocked(auditApi.listPermissionChecks).mockResolvedValue([
      {
        id: 1, user_id: 1, user_name: '李总', operation_type: 'check',
        target_table: 'rbac', target_id: null, detail: null,
        result: 'failed', error_message: '权限不足',
        after_data: { required_roles: ['boss'], user_role: 'employee', is_self: false, target_user_id: 9 },
        ip_address: '127.0.0.1', operate_time: '2026-08-11T12:00:00',
      },
    ] as any)
    const wrapper = mountView()
    await flushPromises()
    const tab = wrapper.findAll('.el-tabs__item').find((t) => t.text().includes('权限检查日志'))
    await tab!.trigger('click')
    await flushPromises()
    expect(auditApi.listPermissionChecks).toHaveBeenCalled()
    expect(wrapper.text()).toContain('权限不足')
  })
})
