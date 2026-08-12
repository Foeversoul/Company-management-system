import { ElMessage } from 'element-plus'
import { chatApi, streamMessage } from '@/api/chat'
import { useChatStore } from '@/stores/chat'

// 对话逻辑组合式函数
export function useChat() {
  const chatStore = useChatStore()

  /** 发送消息（非流式） */
  async function sendMessage(text: string) {
    if (!text.trim() || chatStore.loading) return

    chatStore.addMessage('user', text)
    chatStore.loading = true

    try {
      const result: any = await chatApi.sendMessage(chatStore.sessionId, text)
      chatStore.addMessage('assistant', result.answer, result.model_type, result.fallback_used)
      if (result.fallback_used) {
        ElMessage.warning('目标模型不可用，已自动切换到云端模型')
      }
    } catch (err) {
      console.error('[useChat] 非流式请求失败:', err)
      chatStore.addMessage('assistant', '抱歉，处理您的请求时出错，请稍后重试。')
    } finally {
      chatStore.loading = false
    }
  }

  /** 发送消息（流式输出） */
  async function sendMessageStream(text: string) {
    if (!text.trim() || chatStore.streaming) return

    chatStore.addMessage('user', text)
    chatStore.addMessage('assistant', '')
    chatStore.streaming = true

    await streamMessage(
      chatStore.sessionId,
      text,
      (chunk) => chatStore.appendToLastMessage(chunk),
      () => { chatStore.streaming = false },
      (err) => {
        console.error('[useChat] 流式传输错误:', err)
        chatStore.streaming = false
        chatStore.addMessage('assistant', '抱歉，连接中断，请稍后重试。')
      },
      undefined,
      // 降级回调：后端通知目标模型不可用，已切换到备用模型
      (target) => {
        chatStore.markLastMessageFallback(target)
        ElMessage.warning(`目标模型不可用，已自动切换到${target === 'cloud' ? '云端模型' : target}`)
      },
    )
  }

  return {
    store: chatStore,
    sendMessage,
    sendMessageStream,
  }
}
