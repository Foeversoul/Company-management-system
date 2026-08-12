import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ChatInput from '@/components/chat/ChatInput.vue'

describe('ChatInput', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('输入内容时触发 update:modelValue', async () => {
    const wrapper = mount(ChatInput, { props: { modelValue: '' } })
    await wrapper.find('textarea').setValue('你好')
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual(['你好'])
  })

  it('空内容时发送按钮禁用', () => {
    const wrapper = mount(ChatInput, { props: { modelValue: '' } })
    expect(wrapper.find('.send-btn').attributes('disabled')).toBeDefined()
  })

  it('有内容时发送按钮可用', () => {
    const wrapper = mount(ChatInput, { props: { modelValue: 'hello' } })
    expect(wrapper.find('.send-btn').attributes('disabled')).toBeUndefined()
  })

  it('点击发送按钮（防抖 300ms 后）触发 send', async () => {
    const wrapper = mount(ChatInput, { props: { modelValue: 'hello' } })
    await wrapper.find('.send-btn').trigger('click')
    expect(wrapper.emitted('send')).toBeUndefined()
    vi.advanceTimersByTime(300)
    expect(wrapper.emitted('send')).toHaveLength(1)
  })

  it('Enter 发送、Shift+Enter 不发送', async () => {
    const wrapper = mount(ChatInput, { props: { modelValue: 'hi' } })
    const textarea = wrapper.find('textarea')

    // Shift+Enter：不应触发发送
    await textarea.trigger('keydown', { key: 'Enter', shiftKey: true })
    vi.advanceTimersByTime(300)
    expect(wrapper.emitted('send')).toBeUndefined()

    // 普通 Enter：触发发送
    await textarea.trigger('keydown', { key: 'Enter', shiftKey: false })
    vi.advanceTimersByTime(300)
    expect(wrapper.emitted('send')).toHaveLength(1)
  })

  it('disabled 状态下按钮与输入框禁用', () => {
    const wrapper = mount(ChatInput, { props: { modelValue: 'x', disabled: true } })
    expect(wrapper.find('.send-btn').attributes('disabled')).toBeDefined()
    expect(wrapper.find('textarea').attributes('disabled')).toBeDefined()
  })
})
