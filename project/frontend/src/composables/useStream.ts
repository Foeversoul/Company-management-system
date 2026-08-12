import { ref } from 'vue'
import { streamMessage } from '@/api/chat'
import { useChatStore } from '@/stores/chat'

// SSE 流式输出组合式函数
export function useStream() {
  const chatStore = useChatStore()
  const isStreaming = ref(false)

  async function startStream(message: string) {
    if (isStreaming.value) return
    isStreaming.value = true
    chatStore.addMessage('user', message)
    chatStore.addMessage('assistant', '')

    await streamMessage(
      chatStore.sessionId,
      message,
      (chunk) => chatStore.appendToLastMessage(chunk),
      () => { isStreaming.value = false },
      () => { isStreaming.value = false },
    )
  }

  return { isStreaming, startStream }
}
