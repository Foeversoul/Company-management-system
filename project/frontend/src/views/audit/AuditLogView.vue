<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  auditApi,
  type AuditLogItem,
  type PermissionCheckItem,
} from '@/api/audit'
import { formatTime, truncate } from '@/utils/format'

// ========== 静态选项（与后端枚举/模块映射一一对应） ==========
const TYPE_OPTIONS = [
  { label: '新增', value: 'create' },
  { label: '修改', value: 'update' },
  { label: '删除', value: 'delete' },
  { label: '查询', value: 'select' },
  { label: '权限检查', value: 'check' },
  { label: '核算', value: 'settle' },
]
const MODULE_OPTIONS = [
  { label: '工资', value: 'salary' },
  { label: '用户', value: 'user' },
  { label: '角色权限', value: 'role' },
  { label: '公告', value: 'announcement' },
  { label: 'AI对话', value: 'chat' },
  { label: '认证', value: 'auth' },
  { label: '系统配置', value: 'system' },
  { label: '审计', value: 'audit' },
]
// 操作类型 → 中文（表格/详情展示）
const TYPE_CN: Record<string, string> = {
  create: '新增', update: '修改', delete: '删除',
  select: '查询', check: '权限检查', settle: '核算',
  POST: '新增', PUT: '修改', DELETE: '删除',
}
// 模块 → 中文
const MODULE_CN: Record<string, string> = {
  salary: '工资', user: '用户', role: '角色权限', announcement: '公告',
  chat: 'AI对话', auth: '认证', system: '系统配置', audit: '审计',
}

// 模块值 → 中文标签（空值兜底为 '-'）
function moduleLabel(module: string | null | undefined): string {
  return (module && MODULE_CN[module]) || module || '-'
}

// ========== 操作审计日志状态 ==========
const logs = ref<AuditLogItem[]>([])
const total = ref(0)
const loading = ref(false)
const query = reactive({
  user_id: undefined as number | undefined,
  operation_type: '',
  module: '',
  result: '',
  keyword: '',
  time_range: [] as string[], // [start, end]
  page: 1,
  page_size: 20,
})

// ========== 详情弹窗状态 ==========
const detailVisible = ref(false)
const detailRow = ref<AuditLogItem | null>(null)

// 过滤空值并组装后端查询参数（键名与后端 snake_case 保持一致）
function buildParams() {
  const p: Record<string, any> = { page: query.page, page_size: query.page_size }
  if (query.user_id !== undefined && query.user_id !== null) p.user_id = query.user_id
  if (query.operation_type) p.operation_type = query.operation_type
  if (query.module) p.module = query.module
  if (query.result) p.result = query.result
  if (query.keyword) p.keyword = query.keyword
  if (query.time_range?.length === 2) {
    p.start_time = query.time_range[0]
    p.end_time = query.time_range[1]
  }
  return p
}

async function fetchLogs() {
  loading.value = true
  try {
    const res = await auditApi.list(buildParams())
    logs.value = res.items
    total.value = res.total
  } catch {
    logs.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function handleSearch() { query.page = 1; fetchLogs() }
function handleReset() {
  query.user_id = undefined
  query.operation_type = ''
  query.module = ''
  query.result = ''
  query.keyword = ''
  query.time_range = []
  query.page = 1
  fetchLogs()
}
function handlePageChange(p: number) { query.page = p; fetchLogs() }
function handleSizeChange(s: number) { query.page_size = s; query.page = 1; fetchLogs() }

// ========== 导出（CSV / Excel，复用当前筛选条件） ==========
function handleExport(format: 'csv' | 'xlsx') {
  if (total.value === 0) {
    ElMessage.warning('当前筛选条件下无数据可导出')
    return
  }
  const params = buildParams()
  delete params.page
  delete params.page_size
  // 后端返回 Blob 流，通过隐藏 a 标签触发浏览器下载
  auditApi.exportLogs(format, params).then((resp: any) => {
    const blob = resp.data as Blob
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    // 文件名优先取后端 Content-Disposition，取不到则按格式兜底
    const disposition = resp.headers?.['content-disposition'] || ''
    const match = /filename="?([^";]+)"?/.exec(disposition)
    a.download = match ? decodeURIComponent(match[1]) : `audit_logs.${format}`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }).catch(() => { /* 错误已由 request 拦截器统一提示 */ })
}

// ========== 详情弹窗 ==========
function openDetail(row: AuditLogItem) {
  detailRow.value = row
  detailVisible.value = true
}
function formatJSON(data: unknown): string {
  if (data === null || data === undefined) return '-'
  try { return JSON.stringify(data, null, 2) } catch { return String(data) }
}

// ========== 权限检查日志（保持原功能，兼容新旧字段） ==========
const permLogs = ref<PermissionCheckItem[]>([])
const permLoading = ref(false)
const permResultFilter = ref<'success' | 'denied' | ''>('')
const activeTab = ref<'operation' | 'permission'>('operation')

async function loadPermLogs() {
  permLoading.value = true
  try {
    const params = permResultFilter.value
      ? { result: permResultFilter.value, limit: 100 }
      : { limit: 100 }
    permLogs.value = await auditApi.listPermissionChecks(params)
  } catch {
    permLogs.value = []
  } finally {
    permLoading.value = false
  }
}

function handleTabChange(tab: string | number) {
  if (tab === 'permission' && permLogs.value.length === 0) {
    loadPermLogs()
  }
}

onMounted(fetchLogs)
</script>

<template>
  <div class="page-container">
    <!-- 页面标题栏 -->
    <div class="page-header">
      <div class="header-icon">
        <el-icon :size="26"><Document /></el-icon>
      </div>
      <div class="header-text">
        <h2>审计日志</h2>
        <p>追踪系统关键操作与权限检查记录，支持多维筛选与导出</p>
      </div>
    </div>

    <!-- 内容卡片 -->
    <div class="page-card">
      <el-tabs v-model="activeTab" @tab-change="handleTabChange" class="audit-tabs">
        <!-- ============ 操作审计日志 ============ -->
        <el-tab-pane label="操作审计日志" name="operation">
          <!-- 筛选区 -->
          <div class="query-section">
            <div class="section-title">筛选条件</div>
            <el-form :inline="true" class="query-form">
              <el-form-item label="操作人ID">
                <el-input-number v-model="query.user_id" :min="1" controls-position="right"
                                 placeholder="操作人ID" style="width: 130px" />
              </el-form-item>
              <el-form-item label="操作类型">
                <el-select v-model="query.operation_type" clearable placeholder="全部" style="width: 120px">
                  <el-option v-for="o in TYPE_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
                </el-select>
              </el-form-item>
              <el-form-item label="模块">
                <el-select v-model="query.module" clearable placeholder="全部" style="width: 130px">
                  <el-option v-for="o in MODULE_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
                </el-select>
              </el-form-item>
              <el-form-item label="结果">
                <el-select v-model="query.result" clearable placeholder="全部" style="width: 100px">
                  <el-option label="成功" value="success" />
                  <el-option label="失败" value="failed" />
                </el-select>
              </el-form-item>
              <el-form-item label="时间范围">
                <el-date-picker v-model="query.time_range" type="datetimerange"
                                range-separator="至" start-placeholder="开始时间" end-placeholder="结束时间"
                                value-format="YYYY-MM-DD HH:mm:ss" style="width: 360px" />
              </el-form-item>
              <el-form-item label="关键词">
                <el-input v-model="query.keyword" clearable placeholder="内容/原因/目标" style="width: 160px" />
              </el-form-item>
              <el-form-item>
                <el-button type="primary" @click="handleSearch">查询</el-button>
                <el-button @click="handleReset">重置</el-button>
                <el-button type="success" plain :disabled="loading" @click="handleExport('csv')">
                  <el-icon><Download /></el-icon>导出 CSV
                </el-button>
                <el-button type="success" plain :disabled="loading" @click="handleExport('xlsx')">
                  <el-icon><Download /></el-icon>导出 Excel
                </el-button>
              </el-form-item>
            </el-form>
          </div>

          <el-divider style="margin: 0 0 20px" />

          <!-- 结果区 -->
          <div class="result-section">
            <div class="result-header">
              <span class="section-title" style="margin-bottom: 0">日志列表（共 {{ total }} 条）</span>
            </div>
            <el-table :data="logs" v-loading="loading" stripe class="data-table">
              <el-table-column prop="id" label="ID" width="70" />
              <el-table-column label="操作人" width="130">
                <template #default="{ row }">
                  <span class="user-cell">{{ row.user_name || '未知' }}</span>
                  <span class="user-id">#{{ row.user_id }}</span>
                </template>
              </el-table-column>
              <el-table-column label="模块" width="100">
                <template #default="{ row }">{{ moduleLabel(row.module) }}</template>
              </el-table-column>
              <el-table-column label="操作类型" width="100">
                <template #default="{ row }">
                  <el-tag size="small" effect="plain"
                          :type="row.operation_type === 'delete' ? 'danger' : row.operation_type === 'create' ? 'success' : 'primary'">
                    {{ TYPE_CN[row.operation_type] || row.operation_type }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="目标对象" width="160">
                <template #default="{ row }">
                  {{ row.target_table }}<span v-if="row.target_id !== null && row.target_id !== undefined">#{{ row.target_id }}</span>
                </template>
              </el-table-column>
              <el-table-column label="操作内容" min-width="220">
                <template #default="{ row }">
                  <span :title="row.detail || ''">{{ truncate(row.detail || '-', 30) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="结果" width="90">
                <template #default="{ row }">
                  <el-tag :type="row.result === 'success' ? 'success' : 'danger'" size="small">
                    {{ row.result === 'success' ? '成功' : '失败' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="操作时间" width="170">
                <template #default="{ row }">{{ formatTime(row.operate_time) }}</template>
              </el-table-column>
              <el-table-column label="操作" width="90" fixed="right">
                <template #default="{ row }">
                  <el-button type="primary" link size="small" @click="openDetail(row)">详情</el-button>
                </template>
              </el-table-column>
              <template #empty>
                <el-empty description="暂无符合条件的审计日志，请调整筛选条件后重试" />
              </template>
            </el-table>

            <el-pagination
              v-model:current-page="query.page"
              v-model:page-size="query.page_size"
              :total="total"
              :page-sizes="[10, 20, 50, 100]"
              layout="total, sizes, prev, pager, next, jumper"
              @current-change="handlePageChange"
              @size-change="handleSizeChange"
              class="data-pagination"
            />
          </div>
        </el-tab-pane>

        <!-- ============ 权限检查日志 ============ -->
        <el-tab-pane label="权限检查日志" name="permission">
          <div class="perm-header">
            <span class="section-title" style="margin-bottom: 0">权限检查事件记录</span>
            <div class="perm-filter">
              <span class="filter-label">结果过滤：</span>
              <el-select
                v-model="permResultFilter"
                placeholder="全部"
                clearable
                style="width: 160px"
                @change="loadPermLogs"
              >
                <el-option label="全部" value="" />
                <el-option label="通过 (success)" value="success" />
                <el-option label="拒绝 (denied)" value="denied" />
              </el-select>
              <el-button @click="loadPermLogs">
                <el-icon><Refresh /></el-icon>刷新
              </el-button>
            </div>
          </div>

          <el-table :data="permLogs" v-loading="permLoading" stripe class="data-table">
            <el-table-column label="操作人" width="150">
              <template #default="{ row }">
                <span class="user-cell">{{ row.user_name || '未知' }}</span>
                <span class="user-id">#{{ row.user_id }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作类型" width="120">
              <template #default="{ row }">
                {{ row.after_data?.action_desc || row.after_data?.action || row.detail || '权限检查' }}
              </template>
            </el-table-column>
            <el-table-column label="目标用户" width="100">
              <template #default="{ row }">{{ row.after_data?.target_user_id ?? '-' }}</template>
            </el-table-column>
            <el-table-column label="是否本人" width="100">
              <template #default="{ row }">
                <el-tag :type="row.after_data?.is_self ? 'info' : 'warning'" size="small" effect="plain">
                  {{ row.after_data?.is_self ? '本人' : '他人' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="结果" width="100">
              <template #default="{ row }">
                <el-tag
                  :type="(row.result || row.after_data?.result) === 'success' ? 'success' : 'danger'"
                  size="small" effect="plain">
                  {{ (row.result || row.after_data?.result) === 'success' ? '通过' : '拒绝' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="当前角色" width="110">
              <template #default="{ row }">{{ row.after_data?.user_role || '-' }}</template>
            </el-table-column>
            <el-table-column label="所需角色" min-width="160">
              <template #default="{ row }">
                {{ (row.after_data?.required_roles || []).join(' / ') || '-' }}
              </template>
            </el-table-column>
            <el-table-column prop="ip_address" label="IP" width="140">
              <template #default="{ row }">{{ row.ip_address || '-' }}</template>
            </el-table-column>
            <el-table-column label="操作时间" width="170">
              <template #default="{ row }">{{ formatTime(row.operate_time) }}</template>
            </el-table-column>
            <el-table-column label="拒绝原因" min-width="220">
              <template #default="{ row }">
                <span v-if="row.error_message || row.after_data?.reason" class="reason-text">
                  {{ row.error_message || row.after_data?.reason }}
                </span>
                <span v-else class="no-reason">-</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- ============ 日志详情弹窗 ============ -->
    <el-dialog v-model="detailVisible" title="审计日志详情" width="680px" :close-on-click-modal="false">
      <template v-if="detailRow">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="日志ID">{{ detailRow.id }}</el-descriptions-item>
          <el-descriptions-item label="操作时间">{{ formatTime(detailRow.operate_time) }}</el-descriptions-item>
          <el-descriptions-item label="操作人ID">{{ detailRow.user_id }}</el-descriptions-item>
          <el-descriptions-item label="操作人姓名">{{ detailRow.user_name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="操作模块">{{ moduleLabel(detailRow.module) }}</el-descriptions-item>
          <el-descriptions-item label="操作类型">
            <el-tag size="small" :type="detailRow.operation_type === 'delete' ? 'danger' : 'primary'" effect="plain">
              {{ TYPE_CN[detailRow.operation_type] || detailRow.operation_type }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="目标对象" :span="2">
            {{ detailRow.target_table }}
            <span v-if="detailRow.target_id !== null && detailRow.target_id !== undefined">#{{ detailRow.target_id }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="操作结果">
            <el-tag :type="detailRow.result === 'success' ? 'success' : 'danger'" size="small">
              {{ detailRow.result === 'success' ? '成功' : '失败' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="IP 地址">{{ detailRow.ip_address || '-' }}</el-descriptions-item>
          <el-descriptions-item label="操作内容" :span="2">{{ detailRow.detail || '-' }}</el-descriptions-item>
          <el-descriptions-item v-if="detailRow.result === 'failed'" label="失败原因" :span="2">
            <span class="reason-text">{{ detailRow.error_message || '-' }}</span>
          </el-descriptions-item>
        </el-descriptions>

        <div v-if="detailRow.before_data" class="detail-json">
          <div class="detail-json-title">操作前数据</div>
          <pre>{{ formatJSON(detailRow.before_data) }}</pre>
        </div>
        <div v-if="detailRow.after_data" class="detail-json">
          <div class="detail-json-title">操作后数据</div>
          <pre>{{ formatJSON(detailRow.after_data) }}</pre>
        </div>
      </template>
      <template #footer>
        <el-button type="primary" @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.page-container {
  animation: fadeIn .4s ease;
}
@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.page-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 20px;
  .header-icon {
    width: 48px; height: 48px;
    border-radius: 12px;
    background: linear-gradient(135deg, #4f6ef7, #7b93fa);
    display: flex;
    align-items: center;
    justify-content: center;
    color: #fff;
    flex-shrink: 0;
  }
  .header-text {
    h2 { margin: 0; font-size: 22px; font-weight: 600; color: #1e293b; }
    p { margin: 4px 0 0; font-size: 13px; color: #94a3b8; }
  }
}

.page-card {
  background: #fff;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 1px 3px rgba(0,0,0,.06);
}

.audit-tabs {
  :deep(.el-tabs__header) { margin-bottom: 20px; }
  :deep(.el-tabs__item) { font-size: 14px; font-weight: 500; }
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #334155;
  margin-bottom: 16px;
}

.query-section {
  .query-form {
    :deep(.el-form-item) { margin-bottom: 12px; }
  }
}

.result-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.perm-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.perm-filter {
  display: flex;
  align-items: center;
  gap: 8px;
  .filter-label { font-size: 13px; color: #94a3b8; }
}

.data-table {
  :deep(.el-table__header-wrapper th) {
    background: #f8fafc;
    color: #475569;
    font-weight: 600;
    font-size: 13px;
    border-color: #f1f5f9;
  }
  :deep(.el-table__body-wrapper td) {
    border-color: #f1f5f9;
  }
  :deep(.el-table__body tr:hover > td) {
    background: #f1f5ff !important;
  }
  :deep(.el-table--striped .el-table__body tr.el-table__row--striped td) {
    background: #fafbfc;
  }
}

.data-pagination {
  margin-top: 20px;
  justify-content: flex-end;
  :deep(.el-pager li.is-active) { background: #4f6ef7; }
  :deep(.btn-prev), :deep(.btn-next) { border-radius: 6px; }
}

:deep(.el-button) { border-radius: 6px; }

.user-cell { font-weight: 500; color: #334155; }
.user-id { color: #94a3b8; font-size: 12px; margin-left: 4px; }

.reason-text { color: #f56c6c; font-size: 12px; }
.no-reason { color: #c0c4cc; }

.detail-json {
  margin-top: 16px;
  .detail-json-title {
    font-size: 13px;
    font-weight: 600;
    color: #475569;
    margin-bottom: 8px;
  }
  pre {
    background: #f8fafc;
    border: 1px solid #f1f5f9;
    border-radius: 6px;
    padding: 12px;
    font-size: 12px;
    line-height: 1.6;
    color: #475569;
    max-height: 240px;
    overflow: auto;
    margin: 0;
    white-space: pre-wrap;
    word-break: break-all;
  }
}
</style>
