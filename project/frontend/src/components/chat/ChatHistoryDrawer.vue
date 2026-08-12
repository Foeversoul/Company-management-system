<script setup lang="ts">
// 对话历史记录抽屉
// 功能：分页展示当前用户最近 24 小时对话，支持时间段筛选与完整内容查看
import { ref, watch } from 'vue'
import dayjs from 'dayjs'

import { chatApi } from '@/api/chat'
import EmptyState from '@/components/common/EmptyState.vue'
import type { HistoryItem, HistoryQuery } from '@/types/chat'
import { formatTime } from '@/utils/format'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()

const loading = ref(false)
const tableData = ref<HistoryItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const dateRange = ref<[Date, Date] | null>(null)

// 时间快捷项
const shortcuts = [
  { text: '最近24小时', value: () => [dayjs().subtract(1, 'day').toDate(), dayjs().toDate()] },
  { text: '今天', value: () => [dayjs().startOf('day').toDate(), dayjs().toDate()] },
  { text: '近7天', value: () => [dayjs().subtract(7, 'day').toDate(), dayjs().toDate()] },
  { text: '全部', value: () => [new Date('2000-01-01T00:00:00'), dayjs().toDate()] },
]

/** 构造查询参数（时间统一为东八区墙上时间的 ISO 串，与后端存储一致） */
function buildParams(): HistoryQuery {
  const params: HistoryQuery = { page: page.value, page_size: pageSize.value }
  if (dateRange.value) {
    params.start_time = dayjs(dateRange.value[0]).format('YYYY-MM-DDTHH:mm:ss')
    params.end_time = dayjs(dateRange.value[1]).format('YYYY-MM-DDTHH:mm:ss')
  }
  return params
}

/** 加载历史记录 */
async function loadHistory() {
  loading.value = true
  try {
    const res = await chatApi.getHistory(buildParams())
    tableData.value = res.items
    total.value = res.total
  } catch {
    // 错误提示已由 axios 拦截器统一处理
  } finally {
    loading.value = false
  }
}

/** 打开抽屉时加载最近 24 小时记录（immediate 覆盖初始即打开的场景） */
watch(
  () => props.modelValue,
  (open) => {
    if (open) loadHistory()
  },
  { immediate: true },
)

/** 重置筛选并重新加载 */
function handleReset() {
  dateRange.value = null
  page.value = 1
  loadHistory()
}

/** 模型/耗时展示辅助 */
function modelLabel(row: HistoryItem): string {
  if (row.role === 'user') return '-'
  const names: Record<string, string> = { cloud: '云端大模型', rag: '知识库(RAG)' }
  return row.model_type ? (names[row.model_type] ?? row.model_type) : '-'
}

function consumeLabel(row: HistoryItem): string {
  return row.role === 'assistant' && row.consume_time != null ? `${row.consume_time}ms` : '-'
}
</script>

<template>
  <el-drawer
    :model-value="props.modelValue"
    title="对话历史记录"
    size="680px"
    :destroy-on-close="false"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <!-- 筛选区 -->
    <div class="filter-bar">
      <el-date-picker
        v-model="dateRange"
        type="datetimerange"
        range-separator="至"
        start-placeholder="开始时间"
        end-placeholder="结束时间"
        :shortcuts="shortcuts"
        :clearable="true"
        format="YYYY-MM-DD HH:mm:ss"
        @change="page = 1; loadHistory()"
      />
      <el-button :disabled="loading" @click="handleReset">重置</el-button>
      <span class="filter-tip">默认展示最近 24 小时记录</span>
    </div>

    <!-- 记录表格 -->
    <el-table v-loading="loading" :data="tableData" stripe border height="calc(100vh - 260px)">
      <el-table-column type="expand">
        <template #default="{ row }">
          <div class="detail-content">{{ row.content }}</div>
        </template>
      </el-table-column>

      <el-table-column label="时间" width="170">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>

      <el-table-column label="角色" width="80" align="center">
        <template #default="{ row }">
          <el-tag :type="row.role === 'user' ? 'primary' : 'success'" size="small">
            {{ row.role === 'user' ? '提问' : '回答' }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column label="内容" min-width="220">
        <template #default="{ row }">
          <span class="content-ellipsis" :title="row.content">{{ row.content }}</span>
        </template>
      </el-table-column>

      <el-table-column label="模型" width="110">
        <template #default="{ row }">{{ modelLabel(row) }}</template>
      </el-table-column>

      <el-table-column label="耗时" width="90" align="right">
        <template #default="{ row }">{{ consumeLabel(row) }}</template>
      </el-table-column>
    </el-table>

    <!-- 空状态 -->
    <EmptyState v-if="!loading && tableData.length === 0" description="暂无对话记录" />

    <!-- 分页 -->
    <div v-if="total > 0" class="pagination-bar">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @current-change="loadHistory"
        @size-change="page = 1; loadHistory()"
      />
    </div>
  </el-drawer>
</template>

<style scoped lang="scss">
.filter-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;

  .filter-tip {
    font-size: 12px;
    color: #909399;
    margin-left: auto;
  }
}

.detail-content {
  padding: 8px 12px;
  background: #f5f7fa;
  border-radius: 4px;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 240px;
  overflow-y: auto;
}

.content-ellipsis {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: bottom;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>
