<script setup lang="ts">
import StructResultTable from './StructResultTable.vue'
import { User, ChatDotSquare, WarningFilled } from '@element-plus/icons-vue'

const props = defineProps<{
  role: string
  content: string
  modelType?: string
  fallbackUsed?: boolean
}>()

function tryParseStructured(content: string) {
  try {
    const data = JSON.parse(content)
    if (data && data.target_table) return data
  } catch { /* 非结构化内容 */ }
  return null
}

const modelLabels: Record<string, string> = {
  cloud: '云端模型',
  rag: '知识库',
}
</script>

<template>
  <div class="message" :class="props.role">
    <!-- 助手头像 -->
    <div v-if="props.role === 'assistant'" class="msg-avatar">
      <div class="avatar-circle ai">
        <el-icon size="18"><ChatDotSquare /></el-icon>
      </div>
    </div>

    <div class="msg-body" :class="props.role">
      <!-- 元信息 -->
      <div class="msg-meta">
        <span class="msg-sender">{{ props.role === 'user' ? '我' : 'AI 助手' }}</span>
        <span v-if="props.modelType && props.role === 'assistant'" class="model-badge">
          {{ modelLabels[props.modelType] || props.modelType }}
        </span>
        <el-tooltip v-if="props.fallbackUsed" content="原模型不可用，已自动降级" placement="top">
          <el-icon class="fallback-icon"><WarningFilled /></el-icon>
        </el-tooltip>
      </div>

      <!-- 内容区 -->
      <div class="msg-content">
        <StructResultTable v-if="tryParseStructured(props.content)" :data="tryParseStructured(props.content)!" />
        <div v-else class="text-content">{{ props.content }}</div>
      </div>
    </div>

    <!-- 用户头像 -->
    <div v-if="props.role === 'user'" class="msg-avatar">
      <div class="avatar-circle user">
        <el-icon size="18"><User /></el-icon>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.message {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  animation: message-in 0.3s ease;

  &.user { justify-content: flex-end; }
}

@keyframes message-in {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}

.msg-avatar {
  flex-shrink: 0;
}

.avatar-circle {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;

  &.ai {
    background: linear-gradient(135deg, #6366f1, #4f6ef7);
    box-shadow: 0 2px 8px rgba(99, 102, 241, 0.3);
  }

  &.user {
    background: linear-gradient(135deg, #10b981, #059669);
    box-shadow: 0 2px 8px rgba(16, 185, 129, 0.3);
  }
}

.msg-body {
  max-width: 68%;
  display: flex;
  flex-direction: column;

  &.assistant { align-items: flex-start; }
  &.user { align-items: flex-end; }
}

.msg-meta {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 5px;
  padding: 0 4px;
}

.msg-sender {
  font-size: 12px;
  color: #94a3b8;
  font-weight: 500;
}

.model-badge {
  font-size: 11px;
  color: #6366f1;
  background: #eef2ff;
  padding: 1px 8px;
  border-radius: 4px;
  font-weight: 500;
}

.fallback-icon {
  color: #f59e0b;
  font-size: 13px;
  cursor: help;
}

.msg-content {
  padding: 12px 16px;
  border-radius: 12px;
  line-height: 1.65;
  font-size: 14px;

  .assistant & {
    background: #ffffff;
    border: 1px solid #f1f5f9;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  }

  .user & {
    background: linear-gradient(135deg, #6366f1, #4f6ef7);
    color: #ffffff;
  }
}

.text-content {
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
