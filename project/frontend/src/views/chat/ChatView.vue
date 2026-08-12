<script setup lang="ts">
import ChatWindow from '@/components/chat/ChatWindow.vue'
</script>

<template>
  <div class="chat-view">
    <ChatWindow />
  </div>
</template>

<style scoped lang="scss">
.chat-view {
  height: calc(100vh - 120px);
  background: #fff;
  border-radius: 8px;
  overflow: hidden;
}
</style>
