import { defineStore } from 'pinia'
import { ref } from 'vue'

// 对话状态：消息列表、当前会话、流式接收状态
// 注：AI 服务提供商（auto/cloud/dify）由全局 aiService store 统一管理，
//     对话请求固定 force_model=auto，由后端按全局活跃提供商路由。
export const useChatStore = defineStore('chat', () => {
  const sessionId = ref<string>(generateSessionId())
  const messages = ref<Array<{ role: string; content: string; modelType?: string; fallbackUsed?: boolean }>>([])
  const loading = ref(false)
  const streaming = ref(false)

  /** 生成会话 ID */
  function generateSessionId(): string {
    return `sess_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  }

  /** 添加消息 */
  function addMessage(role: string, content: string, modelType?: string, fallbackUsed?: boolean) {
    messages.value.push({ role, content, modelType, fallbackUsed })
  }

  /** 更新最后一条 assistant 消息（流式输出用） */
  function appendToLastMessage(chunk: string) {
    const last = messages.value[messages.value.length - 1]
    if (last && last.role === 'assistant') {
      last.content += chunk
    }
  }

  /** 标记最后一条消息发生降级 */
  function markLastMessageFallback(modelType: string) {
    const last = messages.value[messages.value.length - 1]
    if (last && last.role === 'assistant') {
      last.modelType = modelType
      last.fallbackUsed = true
    }
  }

  /** 清空对话 */
  function clearChat() {
    messages.value = []
    sessionId.value = generateSessionId()
  }

  /** 新建会话 */
  function newSession() {
    sessionId.value = generateSessionId()
    messages.value = []
  }

  /** 重置整个对话状态（登出 / 会话超时 / 用户切换时调用）
   *
   * 会话隔离关键点：messages 与 sessionId 若不清空，
   * 下一用户登录后会看到上一用户的对话并复用其 session_id，
   * 造成前端界面串话与后端会话上下文混淆。
   */
  function reset() {
    messages.value = []
    sessionId.value = generateSessionId()
    loading.value = false
    streaming.value = false
  }

  return {
    sessionId, messages, loading, streaming,
    addMessage, appendToLastMessage, markLastMessageFallback,
    clearChat, newSession, reset,
  }
})
