import { get, post } from './request'
import { storage } from '@/utils/storage'
import type { HistoryPage, HistoryQuery } from '@/types/chat'

// 对话接口
export const chatApi = {
  /** 发送消息（非流式） */
  sendMessage(sessionId: string, message: string, forceModel?: string) {
    return post('/v1/chat/send', {
      session_id: sessionId,
      message,
      force_model: forceModel || 'auto',
    })
  },

  /** 获取可用模型列表 */
  getModels() {
    return get('/v1/chat/models')
  },

  /** 分页查询当前用户对话历史（默认最近 24 小时，支持时间段筛选） */
  getHistory(params: HistoryQuery) {
    return get<HistoryPage>('/v1/chat/history', { params })
  },
}

/**
 * 发送消息（SSE 流式）
 * 使用 fetch + ReadableStream 接收流式响应，逐字输出
 *
 * onFallback 回调用于处理后端降级通知（目标模型不可用时切换到备用模型）
 */
export async function streamMessage(
  sessionId: string,
  message: string,
  onChunk: (chunk: string) => void,
  onDone: () => void,
  onError: (err: Error) => void,
  forceModel?: string,
  onFallback?: (target: string) => void,
): Promise<void> {
  const token = storage.get('token')
  const url = `${import.meta.env.VITE_API_BASE_URL}/v1/chat/stream`

  try {
    const resp = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        session_id: sessionId,
        message,
        force_model: forceModel || 'auto',
      }),
    })

    if (!resp.ok) {
      const errorText = await resp.text()
      throw new Error(`HTTP ${resp.status}: ${errorText}`)
    }

    const reader = resp.body?.getReader()
    if (!reader) throw new Error('流式读取失败')

    const decoder = new TextDecoder()
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      const text = decoder.decode(value)
      const lines = text.split('\n')
      for (const line of lines) {
        if (line.startsWith('data: ') && line !== 'data: [DONE]') {
          const data = line.slice(6)
          // 检测降级通知事件
          const fallbackMatch = data.match(/^\[fallback:(\w+)\]$/)
          if (fallbackMatch) {
            onFallback?.(fallbackMatch[1])
          } else {
            onChunk(data)
          }
        }
      }
    }
    onDone()
  } catch (err) {
    onError(err as Error)
  }
}
