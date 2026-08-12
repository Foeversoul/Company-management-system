<script setup lang="ts">
// 通用表单组件骨架
defineProps<{ modelValue: Record<string, any> }>()
defineEmits<{ 'update:modelValue': [value: Record<string, any>] }>()
</script>

<template>
  <el-form label-width="100px">
    <slot />
  </el-form>
</template>
