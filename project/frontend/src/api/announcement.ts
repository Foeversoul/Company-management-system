import { get, post, put } from './request'

// 公告接口
export const announcementApi = {
  list: () => get('/v1/announcements'),
  get: (id: number) => get(`/v1/announcements/${id}`),
  create: (data: any) => post('/v1/announcements', data),
  updateStatus: (id: number, status: number) =>
    // 后端 update_status 将 status 定义为查询参数，需经 params 传递（勿放 body，否则 422）
    put(`/v1/announcements/${id}/status`, undefined, { params: { status } }),
}
