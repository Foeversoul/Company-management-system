import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import RoleListView from '@/views/role/RoleListView.vue'
import { roleApi } from '@/api/role'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { Permission, RoleListItem } from '@/types/permission'

vi.mock('@/api/role', () => ({
  roleApi: {
    list: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    listPermissions: vi.fn(),
    getPermissions: vi.fn(),
    assign: vi.fn(),
  },
}))

// 保留真实组件，仅替换消息/弹窗调用为无副作用空实现
vi.mock('element-plus', async (importOriginal) => {
  const actual = await importOriginal<typeof import('element-plus')>()
  return {
    ...actual,
    ElMessage: { success: vi.fn(), warning: vi.fn(), error: vi.fn(), info: vi.fn() },
    ElMessageBox: { confirm: vi.fn() },
  }
})

// 角色列表 mock（字段与 RoleListItem 完整一致，供 type-check 校验）
const rolesPayload: RoleListItem[] = [
  { id: 1, role_code: 'boss', role_name: '老板', description: '系统最高权限', permission_count: 13, user_count: 1 },
  { id: 2, role_code: 'finance', role_name: '财务', description: '财务部门', permission_count: 10, user_count: 2 },
  { id: 3, role_code: 'employee', role_name: '员工', description: '普通员工', permission_count: 4, user_count: 8 },
  { id: 4, role_code: 'hr', role_name: '人事', description: '人事部门', permission_count: 5, user_count: 0 },
]

// 全量权限 mock（字段与 Permission 完整一致）
const permissionsPayload: Permission[] = [
  { id: 1, permission_code: 'user:list', permission_name: '查看用户', route_path: '/api/v1/users', method: 'GET' },
  { id: 2, permission_code: 'salary:list', permission_name: '查看工资', route_path: '/api/v1/salaries', method: 'GET' },
  { id: 3, permission_code: 'salary:settle', permission_name: '核算工资', route_path: '/api/v1/salaries/settle', method: 'POST' },
  { id: 4, permission_code: 'announcement:update', permission_name: '发布公告', route_path: '/api/v1/announcements', method: 'POST' },
  { id: 5, permission_code: 'chat:message', permission_name: 'AI 对话', route_path: '/api/v1/chat/message', method: 'POST' },
  { id: 6, permission_code: 'audit:list', permission_name: '查看审计', route_path: '/api/v1/audit-logs', method: 'GET' },
]

function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(RoleListView, {
    global: {
      plugins: [pinia],
      // 页面图标组件在测试环境未注册，stub 掉避免警告；
      // ElTooltip 需渲染默认 slot（内置角色的禁用删除按钮在 tooltip 内）
      stubs: { Lock: true, Plus: true, Warning: true, ElTooltip: { template: '<div><slot /></div>' } },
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

// 全部「删除」按钮（含内置角色 disabled 项）
function findDeleteButtons(wrapper: ReturnType<typeof mountView>) {
  return wrapper.findAll('button').filter((b) => b.text().trim() === '删除')
}

describe('RoleListView（角色权限管理）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(roleApi.list).mockResolvedValue(rolesPayload)
    vi.mocked(roleApi.listPermissions).mockResolvedValue(permissionsPayload)
    vi.mocked(roleApi.getPermissions).mockResolvedValue([])
  })

  it('加载后渲染角色名称、描述与权限状态', async () => {
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('老板')
    expect(wrapper.text()).toContain('人事')
    expect(wrapper.text()).toContain('系统最高权限')
    expect(wrapper.text()).toContain('13 项权限')
    expect(wrapper.text()).toContain('10 项权限')
    expect(wrapper.text()).toContain('4 项权限')
  })

  it('内置角色删除按钮禁用，自定义角色删除按钮可用', async () => {
    const wrapper = mountView()
    await flushPromises()
    const delBtns = findDeleteButtons(wrapper)
    expect(delBtns.length).toBe(4)
    // 前三个为内置角色（boss/finance/employee），删除按钮禁用
    for (const btn of delBtns.slice(0, 3)) {
      expect(btn.attributes('disabled')).toBeDefined()
    }
    // 自定义角色 hr 可删除
    expect(delBtns[3].attributes('disabled')).toBeUndefined()
  })

  it('新增角色：校验通过后调用 create 并提示成功', async () => {
    vi.mocked(roleApi.create).mockResolvedValue({ id: 4 } as any)
    const wrapper = mountView()
    await flushPromises()
    await findButton(wrapper, '新增角色')!.trigger('click')
    await flushPromises()
    await findInput(wrapper, '小写字母开头，如 hr / operator')!.setValue('hr')
    await findInput(wrapper, '如：人事、运营')!.setValue('人事专员')
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(roleApi.create).toHaveBeenCalledWith({
      role_code: 'hr',
      role_name: '人事专员',
      description: null,
    })
    expect(ElMessage.success).toHaveBeenCalledWith('角色创建成功')
  })

  it('新增角色：名称为空时警告且不调用接口', async () => {
    const wrapper = mountView()
    await flushPromises()
    await findButton(wrapper, '新增角色')!.trigger('click')
    await flushPromises()
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(ElMessage.warning).toHaveBeenCalledWith('请输入角色名称')
    expect(roleApi.create).not.toHaveBeenCalled()
  })

  it('新增角色：编码格式非法时警告且不调用接口', async () => {
    const wrapper = mountView()
    await flushPromises()
    await findButton(wrapper, '新增角色')!.trigger('click')
    await flushPromises()
    await findInput(wrapper, '如：人事、运营')!.setValue('人事')
    await findInput(wrapper, '小写字母开头，如 hr / operator')!.setValue('HR-1')
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(ElMessage.warning).toHaveBeenCalledWith(expect.stringContaining('角色编码'))
    expect(roleApi.create).not.toHaveBeenCalled()
  })

  it('编辑角色：编码输入框禁用，保存携带正确角色 id', async () => {
    vi.mocked(roleApi.update).mockResolvedValue({ id: 1 } as any)
    const wrapper = mountView()
    await flushPromises()
    // 第一个「编辑」按钮对应 boss 行
    await findButton(wrapper, '编辑')!.trigger('click')
    await flushPromises()
    // 编辑模式角色编码不可修改
    const codeInput = findInput(wrapper, '小写字母开头，如 hr / operator')!
    expect(codeInput.attributes('disabled')).toBeDefined()
    await findInput(wrapper, '如：人事、运营')!.setValue('老板（超级管理员）')
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(roleApi.update).toHaveBeenCalledWith(1, {
      role_name: '老板（超级管理员）',
      description: '系统最高权限',
    })
    expect(ElMessage.success).toHaveBeenCalledWith('角色修改成功')
  })

  it('删除角色：确认框提示用户数，确认后调用 remove', async () => {
    vi.mocked(roleApi.remove).mockResolvedValue({ id: 4 } as any)
    vi.mocked(ElMessageBox.confirm).mockResolvedValue('confirm' as any)
    const wrapper = mountView()
    await flushPromises()
    await findDeleteButtons(wrapper)[3].trigger('click')
    expect(ElMessageBox.confirm).toHaveBeenCalledWith(
      expect.stringContaining('确定要删除角色「人事」（hr）吗'),
      '删除确认',
      expect.anything(),
    )
    await flushPromises()
    expect(roleApi.remove).toHaveBeenCalledWith(4)
    expect(ElMessage.success).toHaveBeenCalledWith('角色「人事」已删除')
  })

  it('删除角色：用户取消确认框时不调用删除接口', async () => {
    vi.mocked(ElMessageBox.confirm).mockRejectedValue('cancel')
    const wrapper = mountView()
    await flushPromises()
    await findDeleteButtons(wrapper)[3].trigger('click')
    await flushPromises()
    expect(roleApi.remove).not.toHaveBeenCalled()
  })

  it('权限配置：展示警示提示与实时预览计数，保存调用 assign', async () => {
    vi.mocked(roleApi.assign).mockResolvedValue({ success: true } as any)
    const wrapper = mountView()
    await flushPromises()
    await findButton(wrapper, '配置权限')!.trigger('click')
    await flushPromises()
    // 关键提示文案
    expect(wrapper.text()).toContain('权限变更将影响该角色下所有用户')
    expect(wrapper.text()).toContain('无需用户重新登录即可生效')
    // 初始预览计数：0 / 共 6 项
    expect(wrapper.text()).toContain('已勾选 0 项 / 共 6 项')
    // 全选第一组（用户管理）→ 预览计数实时更新为 1
    await findButton(wrapper, '全选')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('已勾选 1 项 / 共 6 项')
    await findButton(wrapper, '保存配置')!.trigger('click')
    await flushPromises()
    expect(roleApi.assign).toHaveBeenCalledWith(1, [1])
    expect(ElMessage.success).toHaveBeenCalledWith(expect.stringContaining('无需重新登录即可生效'))
  })

  it('权限配置：加载失败时提示错误且不填充权限数据', async () => {
    vi.mocked(roleApi.listPermissions).mockRejectedValue(new Error('network'))
    const wrapper = mountView()
    await flushPromises()
    await findButton(wrapper, '配置权限')!.trigger('click')
    await flushPromises()
    // 组件优先透传接口错误信息
    expect(ElMessage.error).toHaveBeenCalledWith('network')
    // 加载失败时权限列表不填充（0 项），避免展示错误数据
    expect(wrapper.text()).toContain('已勾选 0 项 / 共 0 项')
  })
})
