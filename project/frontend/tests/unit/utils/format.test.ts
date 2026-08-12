import { describe, expect, it } from 'vitest'
import { formatTime, formatMoney, maskName, truncate } from '@/utils/format'

describe('formatTime', () => {
  it('空值返回占位符', () => {
    expect(formatTime('')).toBe('-')
    expect(formatTime(undefined as unknown as string)).toBe('-')
  })

  it('字符串时间按默认格式输出', () => {
    expect(formatTime('2024-01-15 10:30:00')).toBe('2024-01-15 10:30:00')
  })

  it('Date 对象按默认格式输出', () => {
    const d = new Date(2024, 0, 15, 10, 30, 0)
    expect(formatTime(d)).toBe('2024-01-15 10:30:00')
  })

  it('支持自定义格式', () => {
    const d = new Date(2024, 0, 15, 10, 30, 0)
    expect(formatTime(d, 'YYYY-MM')).toBe('2024-01')
  })
})

describe('formatMoney', () => {
  it('数字保留两位小数', () => {
    expect(formatMoney(1234.5)).toBe('1234.50')
  })

  it('字符串数字可转换', () => {
    expect(formatMoney('99.9')).toBe('99.90')
  })

  it('非法输入返回 0.00', () => {
    expect(formatMoney('abc')).toBe('0.00')
    expect(formatMoney(NaN)).toBe('0.00')
  })
})

describe('maskName', () => {
  it('空值或单字符原样返回', () => {
    expect(maskName('')).toBe('')
    expect(maskName('李')).toBe('李')
  })

  it('两字名隐藏中间', () => {
    expect(maskName('李总')).toBe('李*')
  })

  it('三字以上保留首尾', () => {
    expect(maskName('张小明')).toBe('张*明')
    expect(maskName('欧阳娜娜')).toBe('欧**娜')
  })
})

describe('truncate', () => {
  it('空值返回空串', () => {
    expect(truncate('')).toBe('')
  })

  it('短文本原样返回', () => {
    expect(truncate('短文本')).toBe('短文本')
  })

  it('超长文本截断并追加省略号', () => {
    expect(truncate('abcdefghij', 5)).toBe('abcde...')
  })

  it('默认截断长度 50', () => {
    expect(truncate('x'.repeat(60)).length).toBe(53)
  })
})
