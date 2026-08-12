<script setup lang="ts">
// 通用弹窗组件
defineProps<{
  modelValue: boolean
  title?: string
  width?: string
}>()
defineEmits<{ 'update:modelValue': [value: boolean] }>()
</script>

<template>
  <el-dialog
    :model-value="$props.modelValue"
    :title="$props.title"
    :width="$props.width || '500px'"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <slot />
    <template #footer>
      <slot name="footer" />
    </template>
  </el-dialog>
</template>
