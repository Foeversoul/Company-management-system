import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useDebounce } from '@/composables/useDebounce'

describe('useDebounce', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('延迟时间后执行回调', () => {
    const [pending, debounce] = useDebounce(300)
    const fn = vi.fn()
    debounce(fn)
    expect(fn).not.toHaveBeenCalled()
    vi.advanceTimersByTime(300)
    expect(fn).toHaveBeenCalledTimes(1)
  })

  it('pending 在等待期间为 true，执行后恢复 false', () => {
    const [pending, debounce] = useDebounce(300)
    const fn = vi.fn()
    debounce(fn)
    expect(pending.value).toBe(true)
    vi.advanceTimersByTime(300)
    expect(pending.value).toBe(false)
  })

  it('连续调用仅执行最后一次', () => {
    const [_, debounce] = useDebounce(300)
    const fn = vi.fn()
    debounce(fn)
    vi.advanceTimersByTime(200)
    debounce(fn)
    vi.advanceTimersByTime(200)
    debounce(fn)
    vi.advanceTimersByTime(300)
    expect(fn).toHaveBeenCalledTimes(1)
  })

  it('返回的 pending 是 ref（可通过 value 访问）', () => {
    const [pending] = useDebounce(100)
    expect(pending).toHaveProperty('value', false)
  })
})
