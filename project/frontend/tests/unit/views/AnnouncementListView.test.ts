import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AnnouncementListView from '@/views/announcement/AnnouncementListView.vue'
import { announcementApi } from '@/api/announcement'
import { useUserStore } from '@/stores/user'

vi.mock('@/api/announcement', () => ({
  announcementApi: { list: vi.fn(), get: vi.fn(), create: vi.fn(), updateStatus: vi.fn() },
}))

const listPayload = [
  { id: 1, title: '关于端午节的放假通知', publish_time: '2026-06-01 09:00:00', status: 1 },
  { id: 2, title: 'Q3 绩效考核方案', publish_time: '2026-08-01 10:00:00', status: 0 },
]

function mountWith(roleCode = 'employee') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const user = useUserStore()
  user.$patch({ roleCode })
  return mount(AnnouncementListView, { global: { plugins: [pinia] } })
}

describe('AnnouncementListView（公告中心）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(announcementApi.list).mockResolvedValue(listPayload)
  })

  it('员工无管理权限时不显示"发布公告"按钮', async () => {
    const wrapper = mountWith('employee')
    await flushPromises()
    expect(wrapper.text()).not.toContain('发布公告')
  })

  it('boss 显示"发布公告"按钮', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('发布公告')
  })

  it('finance 同样可发布公告', async () => {
    const wrapper = mountWith('finance')
    await flushPromises()
    expect(wrapper.text()).toContain('发布公告')
  })

  it('加载后渲染公告标题', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('关于端午节的放假通知')
  })

  it('状态标签正确映射（草稿 / 已发布）', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('草稿')
    expect(wrapper.text()).toContain('已发布')
  })

  it('管理角色对已发布公告显示"下架"操作', async () => {
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('下架')
  })

  it('员工不显示下架操作', async () => {
    const wrapper = mountWith('employee')
    await flushPromises()
    expect(wrapper.text()).not.toContain('下架')
  })

  it('空列表显示"暂无公告"占位', async () => {
    vi.mocked(announcementApi.list).mockResolvedValue([])
    const wrapper = mountWith('boss')
    await flushPromises()
    expect(wrapper.text()).toContain('暂无公告')
  })
})
