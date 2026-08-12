import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useChatStore } from '@/stores/chat'

describe('chatStore 会话隔离', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('reset 清空消息、流式状态并重新生成 sessionId', () => {
    const store = useChatStore()
    const oldSession = store.sessionId

    store.addMessage('user', '上一用户的提问')
    store.addMessage('assistant', '上一用户的回答')
    store.loading = true
    store.streaming = true

    store.reset()

    expect(store.messages).toHaveLength(0)
    expect(store.loading).toBe(false)
    expect(store.streaming).toBe(false)
    expect(store.sessionId).not.toBe(oldSession)
  })

  it('reset 后会话 ID 每次重新生成，模拟切换用户后的全新会话', () => {
    const store = useChatStore()
    const first = store.sessionId
    store.reset()
    const second = store.sessionId
    expect(second).not.toBe(first)
    expect(second.startsWith('sess_')).toBe(true)
  })

  it('用户切换后对话历史互不可见（模拟 A→B 连续登录）', () => {
    const store = useChatStore()
    // 用户 A 的对话
    store.addMessage('user', 'A 的问题')
    store.addMessage('assistant', 'A 的答案')
    // 用户切换（登出/登录触发 reset）
    store.reset()
    // 用户 B 开始新对话，看不到 A 的任何内容
    expect(store.messages).toHaveLength(0)
    store.addMessage('user', 'B 的问题')
    expect(store.messages).toHaveLength(1)
    expect(store.messages[0].content).toBe('B 的问题')
  })
})
