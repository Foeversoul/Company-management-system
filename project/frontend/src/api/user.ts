import { get, post, put, del } from './request'

// 用户管理接口
export const userApi = {
  list: (page = 1, pageSize = 20) =>
    get('/v1/users', { params: { page, page_size: pageSize } }),
  get: (id: number) => get(`/v1/users/${id}`),
  create: (data: any) => post('/v1/users', data),
  update: (id: number, data: any) => put(`/v1/users/${id}`, data),
  delete: (id: number) => del(`/v1/users/${id}`),
  changePassword: (id: number, oldPwd: string, newPwd: string) =>
    put(`/v1/users/${id}/password`, { old_password: oldPwd, new_password: newPwd }),
}
