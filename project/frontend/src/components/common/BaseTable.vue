<script setup lang="ts">
// 通用表格组件：封装分页、loading、空状态
defineProps<{
  data: any[]
  loading?: boolean
  total?: number
  page?: number
  pageSize?: number
}>()
defineEmits<{
  'update:page': [value: number]
  'update:pageSize': [value: number]
}>()
</script>

<template>
  <div class="base-table">
    <el-table :data="$props.data" v-loading="$props.loading" border stripe>
      <slot />
    </el-table>
    <el-pagination
      v-if="$props.total"
      class="pagination"
      :current-page="$props.page"
      :page-size="$props.pageSize"
      :total="$props.total"
      layout="total, sizes, prev, pager, next, jumper"
      @update:current-page="$emit('update:page', $event)"
      @update:page-size="$emit('update:pageSize', $event)"
    />
  </div>
</template>

<style scoped lang="scss">
.pagination { margin-top: 16px; display: flex; justify-content: flex-end; }
</style>
