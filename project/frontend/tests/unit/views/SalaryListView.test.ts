import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SalaryListView from '@/views/salary/SalaryListView.vue'
import { salaryApi } from '@/api/salary'
import { userApi } from '@/api/user'
import { useUserStore } from '@/stores/user'
import { ElMessage, ElMessageBox } from 'element-plus'

vi.mock('@/api/salary', () => ({
  salaryApi: { list: vi.fn(), create: vi.fn(), update: vi.fn(), remove: vi.fn(), settle: vi.fn() },
}))
vi.mock('@/api/user', () => ({ userApi: { list: vi.fn() } }))
vi.mock('@/utils/export', () => ({ exportToExcel: vi.fn() }))
vi.mock('element-plus', async (importOriginal) => {
  const actual = await importOriginal<typeof import('element-plus')>()
  return {
    ...actual,
    ElMessage: { success: vi.fn(), warning: vi.fn(), error: vi.fn(), info: vi.fn() },
    ElMessageBox: { confirm: vi.fn() },
  }
})

const listPayload = {
  total: 2,
  page: 1,
  page_size: 20,
  items: [
    {
      id: 1, user_id: 1, real_name: '张三', department: '技术部', role_name: '员工',
      salary_month: '2026-07', base_pay: '8000.00', bonus: '1000.00', deduction: '0.00', total: '9000.00',
      operator_id: 1, create_time: '2026-07-01 10:00:00', is_settled: false,
    },
    {
      id: 2, user_id: 2, real_name: '李四', department: '财务部', role_name: '员工',
      salary_month: '2026-07', base_pay: '9000.00', bonus: '500.00', deduction: '200.00', total: '9300.00',
      operator_id: 1, create_time: '2026-07-01 10:00:00', is_settled: true,
    },
  ],
}

function mountWith(roleCode = 'employee') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const user = useUserStore()
  user.$patch({ roleCode })
  return mount(SalaryListView, {
    global: {
      plugins: [pinia],
      stubs: { Coin: true }, // 图标组件在测试环境未注册，stub 掉避免警告
    },
  })
}

// element-plus 的按钮渲染为原生 <button> 而非 <el-button> 标签，需按标签名+文本查找
function findDeleteButtons(wrapper: ReturnType<typeof mountWith>) {
  return wrapper.findAll('button').filter((b) => b.text().trim() === '删除')
}

function findSettleButton(wrapper: ReturnType<typeof mountWith>) {
  return wrapper.findAll('button').find((b) => b.text().includes('核算当月工资'))
}

describe('SalaryListView（工资查询）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(salaryApi.list).mockResolvedValue(listPayload)
  })

  it('员工角色不显示"新增工资"按钮', async () => {
    const wrapper = mountWith('employee')
    await flushPromises()
    expect(wrapper.text()).not.toContain('新增工资')
  })

  it('boss / finance 显示"新增工资"按钮', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('新增工资')
  })

  it('加载后渲染查询结果总数与员工姓名', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('查询结果（共 2 条）')
    expect(wrapper.text()).toContain('张三')
    expect(wrapper.text()).toContain('李四')
  })

  it('金额以两位小数格式化展示', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('8000.00')
    expect(wrapper.text()).toContain('9000.00')
  })

  it('查询失败时清空列表不抛错', async () => {
    vi.mocked(salaryApi.list).mockRejectedValue(new Error('network'))
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('查询结果（共 0 条）')
  })

  // ===== 删除工资记录功能 =====
  it('员工不显示"删除"按钮（无操作权限）', async () => {
    const wrapper = mountWith('employee')
    await flushPromises()
    expect(wrapper.text()).not.toContain('删除')
  })

  it('boss / finance 显示"删除"按钮', async () => {
    const wrapper = mountWith('finance')
    await flushPromises()
    expect(wrapper.text()).toContain('删除')
  })

  it('点击删除弹出不可撤销确认框，确认后调用删除接口并刷新', async () => {
    vi.mocked(salaryApi.remove).mockResolvedValue({ id: 1 } as any)
    vi.mocked(ElMessageBox.confirm).mockResolvedValue('confirm' as any)
    const wrapper = mountWith('boss')
    await flushPromises()

    const delBtns = findDeleteButtons(wrapper)
    expect(delBtns.length).toBeGreaterThan(0)
    await delBtns[0].trigger('click')

    expect(ElMessageBox.confirm).toHaveBeenCalledWith(
      '确定要删除此工资记录吗？此操作不可撤销',
      '删除确认',
      expect.anything(),
    )
    await flushPromises()
    expect(salaryApi.remove).toHaveBeenCalledWith(1)
    expect(ElMessage.success).toHaveBeenCalled()
  })

  it('用户取消确认框时不调用删除接口', async () => {
    vi.mocked(ElMessageBox.confirm).mockRejectedValue('cancel')
    const wrapper = mountWith('boss')
    await flushPromises()

    const delBtns = findDeleteButtons(wrapper)
    await delBtns[0].trigger('click')
    await flushPromises()

    expect(salaryApi.remove).not.toHaveBeenCalled()
  })

  it('已核算（关联使用）记录点击删除时直接提示禁止，不弹确认框', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()

    // 第二行李四 is_settled=true
    const delBtns = findDeleteButtons(wrapper)
    await delBtns[1].trigger('click')
    await flushPromises()

    expect(ElMessage.warning).toHaveBeenCalledWith(
      expect.stringContaining('财务核算'),
    )
    expect(ElMessageBox.confirm).not.toHaveBeenCalled()
    expect(salaryApi.remove).not.toHaveBeenCalled()
  })

  it('删除接口异常时友好提示且不中断（错误由拦截器统一处理）', async () => {
    vi.mocked(salaryApi.remove).mockRejectedValue(new Error('server error'))
    vi.mocked(ElMessageBox.confirm).mockResolvedValue('confirm' as any)
    const wrapper = mountWith('boss')
    await flushPromises()

    const delBtns = findDeleteButtons(wrapper)
    await delBtns[0].trigger('click')
    await flushPromises()

    // 异常被捕获，不向上抛（组件不崩溃）
    expect(wrapper.exists()).toBe(true)
  })

  // ===== 核算当月工资功能 =====
  it('员工不显示"核算当月工资"按钮（无核算权限）', async () => {
    const wrapper = mountWith('employee')
    await flushPromises()
    expect(findSettleButton(wrapper)).toBeUndefined()
  })

  it('boss / finance 显示"核算当月工资"按钮', async () => {
    const wrapper = mountWith('finance')
    await flushPromises()
    expect(findSettleButton(wrapper)).toBeDefined()
  })

  it('未选择核算月份时提示先选择月份，不弹确认框也不调接口', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    const btn = findSettleButton(wrapper)!
    await btn.trigger('click')
    await flushPromises()

    expect(ElMessage.warning).toHaveBeenCalledWith(expect.stringContaining('选择'))
    expect(ElMessageBox.confirm).not.toHaveBeenCalled()
    expect(salaryApi.settle).not.toHaveBeenCalled()
  })

  it('选择月份后核算：确认框含月份与锁定提示，确认后调用 settle 并提示成功', async () => {
    vi.mocked(salaryApi.settle).mockResolvedValue({ salary_month: '2026-07', count: 2 } as any)
    vi.mocked(ElMessageBox.confirm).mockResolvedValue('confirm' as any)
    const wrapper = mountWith('boss')
    await flushPromises()

    // 通过月份选择器设置核算月份（v-model 绑定 query.salary_month）
    await wrapper.findComponent({ name: 'ElDatePicker' }).setValue('2026-07')
    const btn = findSettleButton(wrapper)!
    await btn.trigger('click')

    expect(ElMessageBox.confirm).toHaveBeenCalledWith(
      expect.stringContaining('2026-07'),
      '工资核算确认',
      expect.anything(),
    )
    await flushPromises()
    expect(salaryApi.settle).toHaveBeenCalledWith('2026-07')
    expect(ElMessage.success).toHaveBeenCalledWith(expect.stringContaining('核算完成'))
  })

  it('取消核算确认框时不调用核算接口', async () => {
    vi.mocked(ElMessageBox.confirm).mockRejectedValue('cancel')
    const wrapper = mountWith('boss')
    await flushPromises()

    await wrapper.findComponent({ name: 'ElDatePicker' }).setValue('2026-07')
    const btn = findSettleButton(wrapper)!
    await btn.trigger('click')
    await flushPromises()

    expect(salaryApi.settle).not.toHaveBeenCalled()
  })

  it('核算接口异常时不中断（错误由拦截器统一处理）', async () => {
    vi.mocked(salaryApi.settle).mockRejectedValue(new Error('server error'))
    vi.mocked(ElMessageBox.confirm).mockResolvedValue('confirm' as any)
    const wrapper = mountWith('boss')
    await flushPromises()

    await wrapper.findComponent({ name: 'ElDatePicker' }).setValue('2026-07')
    const btn = findSettleButton(wrapper)!
    await btn.trigger('click')
    await flushPromises()

    expect(wrapper.exists()).toBe(true)
  })
})
