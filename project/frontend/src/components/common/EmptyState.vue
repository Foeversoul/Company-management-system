<script setup lang="ts">
defineProps<{ description?: string }>()
</script>

<template>
  <el-empty :description="$props.description || '暂无数据'" />
</template>
