import { describe, expect, it } from 'vitest'
import {
  validateUsername,
  validatePassword,
  validatePhone,
  validateMonth,
} from '@/utils/validate'

// 将回调风格的校验函数包装为 Promise，便于断言通过/失败
function run(fn: (rule: unknown, value: string, cb: (err?: Error) => void) => void, value: string) {
  return new Promise<string>((resolve, reject) => {
    fn(undefined, value, (err?: Error) => (err ? reject(err.message) : resolve('ok')))
  })
}

describe('validateUsername', () => {
  it('空值提示请输入用户名', async () => {
    await expect(run(validateUsername, '')).rejects.toBe('请输入用户名')
  })

  it('少于 4 位拒绝', async () => {
    await expect(run(validateUsername, 'abc')).rejects.toBe('用户名为 4-64 位字母数字下划线')
  })

  it('包含非法字符拒绝', async () => {
    await expect(run(validateUsername, 'abc-123')).rejects.toBe('用户名为 4-64 位字母数字下划线')
  })

  it('合法用户名通过', async () => {
    await expect(run(validateUsername, 'boss_admin')).resolves.toBe('ok')
  })
})

describe('validatePassword', () => {
  it('空值提示请输入密码', async () => {
    await expect(run(validatePassword, '')).rejects.toBe('请输入密码')
  })

  it('少于 6 位拒绝', async () => {
    await expect(run(validatePassword, '12345')).rejects.toBe('密码至少 6 位')
  })

  it('合法密码通过', async () => {
    await expect(run(validatePassword, '123456')).resolves.toBe('ok')
  })
})

describe('validatePhone', () => {
  it('空值跳过校验（非必填）', async () => {
    await expect(run(validatePhone, '')).resolves.toBe('ok')
  })

  it('非法手机号拒绝', async () => {
    await expect(run(validatePhone, '12345')).rejects.toBe('手机号格式错误')
    await expect(run(validatePhone, '12345678901')).rejects.toBe('手机号格式错误')
  })

  it('合法手机号通过', async () => {
    await expect(run(validatePhone, '13812345678')).resolves.toBe('ok')
  })
})

describe('validateMonth', () => {
  it('空值提示请选择月份', async () => {
    await expect(run(validateMonth, '')).rejects.toBe('请选择月份')
  })

  it('格式非法拒绝', async () => {
    await expect(run(validateMonth, '2024/01')).rejects.toBe('月份格式错误')
    await expect(run(validateMonth, '2024-1')).rejects.toBe('月份格式错误')
  })

  it('合法月份通过', async () => {
    await expect(run(validateMonth, '2024-01')).resolves.toBe('ok')
  })
})
