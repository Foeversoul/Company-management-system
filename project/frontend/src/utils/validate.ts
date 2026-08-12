// 表单校验工具

/** 校验用户名（4-64 位字母数字下划线） */
export function validateUsername(rule: any, value: string, callback: any) {
  if (!value) return callback(new Error('请输入用户名'))
  if (!/^\w{4,64}$/.test(value)) return callback(new Error('用户名为 4-64 位字母数字下划线'))
  callback()
}

/** 校验密码（至少 6 位） */
export function validatePassword(rule: any, value: string, callback: any) {
  if (!value) return callback(new Error('请输入密码'))
  if (value.length < 6) return callback(new Error('密码至少 6 位'))
  callback()
}

/** 校验手机号 */
export function validatePhone(rule: any, value: string, callback: any) {
  if (!value) return callback()
  if (!/^1[3-9]\d{9}$/.test(value)) return callback(new Error('手机号格式错误'))
  callback()
}

/** 校验月份 YYYY-MM */
export function validateMonth(rule: any, value: string, callback: any) {
  if (!value) return callback(new Error('请选择月份'))
  if (!/^\d{4}-\d{2}$/.test(value)) return callback(new Error('月份格式错误'))
  callback()
}
