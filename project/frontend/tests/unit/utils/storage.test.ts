import { beforeEach, describe, expect, it } from 'vitest'
import { storage } from '@/utils/storage'

describe('storage（LocalStorage 封装）', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('set/get 支持对象 JSON 序列化', () => {
    storage.set('obj', { a: 1, b: 'x' })
    expect(storage.get('obj')).toEqual({ a: 1, b: 'x' })
  })

  it('字符串值原样读写', () => {
    storage.set('str', 'hello')
    expect(storage.get('str')).toBe('hello')
  })

  it('不存在的键返回 null', () => {
    expect(storage.get('not_exist')).toBeNull()
  })

  it('无法解析的 JSON 回退为原始字符串', () => {
    localStorage.setItem('raw', 'not-json{')
    expect(storage.get('raw')).toBe('not-json{')
  })

  it('remove 删除指定键', () => {
    storage.set('k', 1)
    storage.remove('k')
    expect(storage.get('k')).toBeNull()
  })

  it('clear 清空全部', () => {
    storage.set('a', 1)
    storage.set('b', 2)
    storage.clear()
    expect(storage.get('a')).toBeNull()
    expect(storage.get('b')).toBeNull()
  })
})
