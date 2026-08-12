<script setup lang="ts">
defineProps<{ message?: string }>()
</script>

<template>
  <el-result icon="error" :sub-title="$props.message || '加载失败，请重试'">
    <template #extra>
      <el-button type="primary" @click="$emit('retry')">重试</el-button>
    </template>
  </el-result>
</template>
