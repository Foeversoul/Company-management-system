<script setup lang="ts">
import { ref, nextTick, watch, computed, onMounted } from 'vue'
import { useChat } from '@/composables/useChat'
import MessageBubble from './MessageBubble.vue'
import ChatInput from './ChatInput.vue'
import SkeletonLoader from './SkeletonLoader.vue'
import ModelSelector from './ModelSelector.vue'
import PromptPanel from './PromptPanel.vue'
import ChatHistoryDrawer from './ChatHistoryDrawer.vue'
import { useAiServiceStore } from '@/stores/aiService'

const { store, sendMessageStream } = useChat()
const aiService = useAiServiceStore()
const inputText = ref('')
const messageListRef = ref<HTMLElement>()
const showPrompts = ref(true)
const showHistory = ref(false)

// 使用 computed 获取消息列表（响应式）
const messages = computed(() => store.messages)
const streaming = computed(() => store.streaming)
const loading = computed(() => store.loading)

// 初始化对话并拉取全局 AI 服务活跃提供商
onMounted(() => {
  aiService.loadStatus()
})

// 发送消息
async function handleSend() {
  const text = inputText.value.trim()
  if (!text || store.streaming) return
  inputText.value = ''
  await sendMessageStream(text)
  scrollToBottom()
}

// 点击提示词：填入输入框，用户可直接发送或修改
function handlePromptSelect(text: string) {
  inputText.value = text
}

// 清空对话
function handleClear() {
  store.clearChat()
}

// 滚动到底部
function scrollToBottom() {
  nextTick(() => {
    if (messageListRef.value) {
      messageListRef.value.scrollTop = messageListRef.value.scrollHeight
    }
  })
}

// 监听消息变化自动滚动
watch(() => messages.value.length, scrollToBottom)
watch(() => messages.value[messages.value.length - 1]?.content, scrollToBottom)
</script>

<template>
  <div class="chat-window">
    <!-- 消息列表 -->
    <div ref="messageListRef" class="message-list">
      <div v-if="messages.length === 0" class="empty-area">
        <PromptPanel v-if="showPrompts" @select="handlePromptSelect" />
        <div v-else class="empty-tip">
          <el-icon size="48"><ChatDotRound /></el-icon>
          <p>开始与 AI 助手对话吧</p>
          <p class="hint">支持自然语言查询工资、公告等信息</p>
        </div>
      </div>
      <template v-else>
        <MessageBubble
          v-for="(msg, idx) in messages"
          :key="idx"
          :role="msg.role"
          :content="msg.content"
          :model-type="msg.modelType"
          :fallback-used="msg.fallbackUsed"
        />
        <SkeletonLoader v-if="loading" />
      </template>
    </div>

    <!-- 输入区 -->
    <div class="input-area">
      <div class="input-toolbar">
        <div class="toolbar-left">
          <ModelSelector />
        </div>
        <div class="toolbar-right">
          <el-button text @click="showHistory = true">
            <el-icon><Clock /></el-icon>
            历史记录
          </el-button>
          <el-button text @click="showPrompts = !showPrompts">
            <el-icon><ChatLineRound /></el-icon>
            {{ showPrompts ? '收起提示' : '快捷提示' }}
          </el-button>
          <el-button text @click="handleClear">
            <el-icon><Delete /></el-icon>
            清空对话
          </el-button>
        </div>
      </div>
      <ChatInput v-model="inputText" :disabled="streaming" @send="handleSend" />
    </div>

    <!-- 对话历史记录抽屉 -->
    <ChatHistoryDrawer v-model="showHistory" />
  </div>
</template>

<style scoped lang="scss">
.chat-window {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}
.empty-area {
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.empty-tip {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #909399;
  p { margin: 8px 0; }
  .hint { font-size: 13px; }
}
.input-area {
  border-top: 1px solid #ebeef5;
  padding: 12px;
}
.input-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.toolbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
}
.toolbar-right {
  display: flex;
  gap: 4px;
}
</style>
