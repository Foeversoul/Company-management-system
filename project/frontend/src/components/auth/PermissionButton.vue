<script setup lang="ts">
import { usePermission } from '@/composables/usePermission'

const props = defineProps<{
  roles: string[]  // 允许的角色列表
}>()

const { hasRole } = usePermission()
// 角色不匹配则不渲染
const visible = hasRole(props.roles)
</script>

<template>
  <el-button v-if="visible" v-bind="$attrs">
    <slot />
  </el-button>
</template>
