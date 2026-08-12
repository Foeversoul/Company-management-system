<script setup lang="ts">
import { exportToExcel } from '@/utils/export'

const props = defineProps<{
  data: {
    target_table: string
    operation_type: string
    conditions?: string
    [key: string]: any
  }
}>()

// 将结构化操作参数渲染为可读表格
function exportData() {
  exportToExcel([props.data], `操作参数_${props.data.target_table}`)
}
</script>

<template>
  <div class="struct-result">
    <div class="result-header">
      <el-tag type="success">{{ props.data.operation_type }}</el-tag>
      <span class="table-name">{{ props.data.target_table }}</span>
      <el-button text size="small" @click="exportData">
        <el-icon><Download /></el-icon>
        导出
      </el-button>
    </div>
    <el-descriptions :column="1" border size="small">
      <el-descriptions-item
        v-for="(value, key) in props.data"
        :key="key"
        :label="String(key)"
      >
        {{ value }}
      </el-descriptions-item>
    </el-descriptions>
  </div>
</template>

<style scoped lang="scss">
.struct-result { margin: 4px 0; }
.result-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  .table-name { font-weight: 600; }
}
</style>
