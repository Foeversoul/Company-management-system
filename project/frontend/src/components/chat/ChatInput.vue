<script setup lang="ts">
import { useDebounce } from '@/composables/useDebounce'
import { Promotion } from '@element-plus/icons-vue'

const props = defineProps<{
  modelValue: string
  disabled?: boolean
}>()
const emit = defineEmits<{
  'update:modelValue': [value: string]
  send: []
}>()

const [pending, debounce] = useDebounce(300)

function onInput(value: string) {
  emit('update:modelValue', value)
}

function onSend() {
  debounce(() => emit('send'))
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    onSend()
  }
}
</script>

<template>
  <div class="chat-input">
    <div class="input-wrapper">
      <el-input
        :model-value="props.modelValue"
        :disabled="props.disabled"
        type="textarea"
        :rows="1"
        :autosize="{ minRows: 1, maxRows: 4 }"
        placeholder="输入消息，Enter 发送，Shift+Enter 换行"
        resize="none"
        class="input-field"
        @input="onInput"
        @keydown="onKeydown"
      />
      <el-button
        type="primary"
        :disabled="props.disabled || !props.modelValue.trim()"
        :loading="pending"
        class="send-btn"
        @click="onSend"
      >
        <el-icon size="18"><Promotion /></el-icon>
      </el-button>
    </div>
    <p class="input-hint">Enter 发送 · Shift+Enter 换行</p>
  </div>
</template>

<style scoped lang="scss">
.chat-input {
  padding: 16px 20px 12px;
}

.input-wrapper {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 8px 8px 8px 16px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;

  &:focus-within {
    border-color: #a5b4fc;
    box-shadow: 0 2px 16px rgba(99, 102, 241, 0.08);
  }
}

.input-field {
  flex: 1;

  :deep(.el-textarea__inner) {
    border: none !important;
    box-shadow: none !important;
    padding: 6px 0;
    font-size: 14px;
    line-height: 1.6;
    resize: none;
    background: transparent;

    &::placeholder { color: #94a3b8; }
  }
}

.send-btn {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  flex-shrink: 0;
  transition: all 0.2s ease;

  &:not(:disabled):hover {
    transform: scale(1.05);
  }
}

.input-hint {
  text-align: center;
  font-size: 11px;
  color: #cbd5e1;
  margin: 6px 0 0;
}
</style>
