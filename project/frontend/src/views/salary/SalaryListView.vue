<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  salaryApi,
  type SalaryItem,
  type SalaryQueryParams,
  type SalaryField,
  type CompareOp,
  type OrderField,
  type OrderDir,
  type SavedQuery,
} from '@/api/salary'
import { userApi } from '@/api/user'
import { useUserStore } from '@/stores/user'
import { formatMoney } from '@/utils/format'
import { exportToExcel } from '@/utils/export'
import { storage } from '@/utils/storage'

const userStore = useUserStore()
// 工资录入/修改权限：boss 与 finance（与后端 can_modify_salary 语义一致）
const canEdit = computed(() => userStore.isBoss || userStore.isFinance)

// ========== 查询条件选项（静态配置，与后端枚举一一对应） ==========
const FIELD_OPTIONS = [
  { label: '基本工资', value: 'base_pay' as SalaryField },
  { label: '应发工资', value: 'total' as SalaryField },
]
const OP_OPTIONS = [
  { label: '大于 >', value: 'gt' as CompareOp },
  { label: '小于 <', value: 'lt' as CompareOp },
  { label: '等于 =', value: 'eq' as CompareOp },
  { label: '大于等于 ≥', value: 'gte' as CompareOp },
  { label: '小于等于 ≤', value: 'lte' as CompareOp },
]
// localStorage 键名：保存的查询条件列表
const SAVED_QUERY_KEY = 'salary_saved_queries'

// ========== 查询条件状态 ==========
const query = reactive({
  mode: 'single' as 'single' | 'range',
  field: 'base_pay' as SalaryField,
  operator: 'gt' as CompareOp,
  value: undefined as number | undefined,
  min_value: undefined as number | undefined,
  max_value: undefined as number | undefined,
  salary_month: '' as string,
  page: 1,
  page_size: 20,
})

// ========== 结果与排序状态 ==========
const list = ref<SalaryItem[]>([])
const total = ref(0)
const loading = ref(false)
const order = reactive({ field: 'salary_month' as OrderField, dir: 'desc' as OrderDir })

// ========== 保存条件弹窗状态 ==========
const savedDialogVisible = ref(false)
const savedName = ref('')
const savedQueries = ref<SavedQuery[]>(storage.get<SavedQuery[]>(SAVED_QUERY_KEY) || [])

// ========== 查询参数构造（单一职责：只负责组装参数） ==========
function buildParams(): SalaryQueryParams {
  const p: SalaryQueryParams = {
    page: query.page,
    page_size: query.page_size,
    order_field: order.field,
    order_dir: order.dir,
  }
  if (query.salary_month) p.salary_month = query.salary_month
  if (query.mode === 'single' && query.value !== undefined) {
    p.field = query.field
    p.operator = query.operator
    p.value = query.value
  } else if (query.mode === 'range') {
    // 范围模式也指定字段，缺省时后端按 total 处理
    p.field = query.field
    if (query.min_value !== undefined) p.min_value = query.min_value
    if (query.max_value !== undefined) p.max_value = query.max_value
  }
  return p
}

// ========== 输入校验（前端非数值反馈，需求7） ==========
function validateBeforeQuery(): string | null {
  if (query.mode === 'single') {
    if (query.value === undefined || query.value === null || isNaN(query.value)) {
      return '请输入有效的数值'
    }
  } else {
    if (query.min_value === undefined && query.max_value === undefined) {
      return '范围模式下请至少输入最小值或最大值'
    }
    if (query.min_value !== undefined && query.max_value !== undefined
        && query.min_value > query.max_value) {
      return '最小值不能大于最大值'
    }
  }
  return null
}

async function handleQuery() {
  const err = validateBeforeQuery()
  if (err) { ElMessage.warning(err); return }
  query.page = 1
  await fetchData()
}

async function fetchData() {
  loading.value = true
  try {
    const res = await salaryApi.list(buildParams())
    list.value = res.items
    total.value = res.total
  } catch (e: any) {
    // request 拦截器已统一弹错误提示，此处仅清空避免残留
    list.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function handleReset() {
  query.value = undefined
  query.min_value = undefined
  query.max_value = undefined
  query.salary_month = ''
  query.mode = 'single'
  query.field = 'base_pay'
  query.operator = 'gt'
  order.field = 'salary_month'
  order.dir = 'desc'
  query.page = 1
  fetchData()
}

// ========== 排序（el-table sort-change → 后端排序，需求4） ==========
function handleSortChange({ prop, order: o }: { prop: string; order: string | null }) {
  if (!prop || !o) {
    order.field = 'salary_month'
    order.dir = 'desc'
  } else {
    order.field = prop as OrderField
    order.dir = o === 'ascending' ? 'asc' : 'desc'
  }
  fetchData()
}

// ========== 分页 ==========
function handlePageChange(p: number) { query.page = p; fetchData() }
function handleSizeChange(s: number) { query.page_size = s; query.page = 1; fetchData() }

// ========== 保存查询条件（localStorage，需求5） ==========
function openSaveDialog() {
  savedName.value = ''
  savedDialogVisible.value = true
}

function saveCurrentQuery() {
  if (!savedName.value.trim()) {
    ElMessage.warning('请输入条件名称')
    return
  }
  const params = buildParams()
  const name = savedName.value.trim()
  // 重名则覆盖，避免重复
  const idx = savedQueries.value.findIndex(q => q.name === name)
  if (idx >= 0) savedQueries.value[idx] = { name, params }
  else savedQueries.value.push({ name, params })
  storage.set(SAVED_QUERY_KEY, savedQueries.value)
  ElMessage.success('查询条件已保存')
  savedName.value = ''
}

function applySavedQuery(item: SavedQuery) {
  const p = item.params
  query.page = p.page ?? 1
  query.page_size = p.page_size ?? 20
  query.salary_month = p.salary_month ?? ''
  query.field = p.field ?? 'base_pay'
  query.operator = p.operator ?? 'gt'
  query.value = p.value !== undefined ? Number(p.value) : undefined
  query.min_value = p.min_value !== undefined ? Number(p.min_value) : undefined
  query.max_value = p.max_value !== undefined ? Number(p.max_value) : undefined
  query.mode = (p.min_value !== undefined || p.max_value !== undefined) ? 'range' : 'single'
  order.field = p.order_field ?? 'salary_month'
  order.dir = p.order_dir ?? 'desc'
  savedDialogVisible.value = false
  fetchData()
}

function deleteSavedQuery(name: string) {
  savedQueries.value = savedQueries.value.filter(q => q.name !== name)
  storage.set(SAVED_QUERY_KEY, savedQueries.value)
}

// ========== 导出 ==========
function handleExport() {
  if (list.value.length === 0) {
    ElMessage.warning('当前无数据可导出')
    return
  }
  exportToExcel(list.value, '工资明细')
}

// ========== 新增/编辑工资（boss/finance 可见） ==========
const dialogVisible = ref(false)
const dialogMode = ref<'create' | 'update'>('update')
const submitting = ref(false)
const editingRow = ref<SalaryItem | null>(null)
const form = reactive({
  user_id: 0,
  salary_month: '',
  base_pay: 0,
  bonus: 0,
  deduction: 0,
})
// 员工下拉选项（boss/finance 均有只读用户列表权限，用于新增时选择员工）
const userOptions = ref<{ id: number; real_name: string; department: string }[]>([])
const userOptionsLoaded = ref(false)

function openCreateDialog() {
  dialogMode.value = 'create'
  editingRow.value = null
  Object.assign(form, { user_id: 0, salary_month: '', base_pay: 0, bonus: 0, deduction: 0 })
  loadUserOptions()
  dialogVisible.value = true
}

function openEditDialog(row: SalaryItem) {
  dialogMode.value = 'update'
  editingRow.value = row
  Object.assign(form, {
    user_id: row.user_id,
    salary_month: row.salary_month,
    base_pay: Number(row.base_pay),
    bonus: Number(row.bonus),
    deduction: Number(row.deduction),
  })
  dialogVisible.value = true
}

async function loadUserOptions() {
  if (userOptionsLoaded.value) return
  try {
    const users = await userApi.list(1, 100)
    userOptions.value = users.map((u: any) => ({
      id: u.id, real_name: u.real_name || u.username, department: u.department || '',
    }))
    userOptionsLoaded.value = true
  } catch { /* 错误已由 request 拦截器统一提示 */ }
}

function validateForm(): boolean {
  if (dialogMode.value === 'create') {
    if (!form.user_id) { ElMessage.warning('请选择员工'); return false }
    if (!form.salary_month) { ElMessage.warning('请选择工资月份'); return false }
  }
  const nums = [form.base_pay, form.bonus, form.deduction]
  if (nums.some(n => n === null || n === undefined || isNaN(n) || n < 0)) {
    ElMessage.warning('金额必须为不小于 0 的数字')
    return false
  }
  return true
}

async function handleSubmit() {
  if (!validateForm()) return
  submitting.value = true
  try {
    if (dialogMode.value === 'create') {
      await salaryApi.create({
        user_id: form.user_id,
        salary_month: form.salary_month,
        base_pay: form.base_pay,
        bonus: form.bonus,
        deduction: form.deduction,
      })
      ElMessage.success('工资记录创建成功')
    } else {
      if (!editingRow.value) return
      await salaryApi.update(editingRow.value.id, {
        base_pay: form.base_pay,
        bonus: form.bonus,
        deduction: form.deduction,
      })
      ElMessage.success('工资记录更新成功')
    }
    dialogVisible.value = false
    fetchData()
  } catch { /* 错误已由 request 拦截器统一提示 */ }
  finally { submitting.value = false }
}

// ========== 删除工资（boss/finance 可见） ==========
async function handleDelete(row: SalaryItem) {
  // 关联使用前置校验：已核算记录禁止删除（后端仍会二次校验）
  if (row.is_settled) {
    ElMessage.warning('该工资记录已进行财务核算，已被工资条/报表关联使用，禁止删除')
    return
  }
  // 二次确认，防止误操作（此操作不可撤销）
  try {
    await ElMessageBox.confirm(
      '确定要删除此工资记录吗？此操作不可撤销',
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger',
      },
    )
  } catch {
    return // 用户取消
  }
  try {
    await salaryApi.remove(row.id)
    ElMessage.success('工资记录删除成功')
    fetchData()
  } catch { /* 网络/数据库/业务错误已由 request 拦截器统一友好提示 */ }
}

// ========== 核算当月工资（boss/finance 可见） ==========
async function handleSettle() {
  // 核算按月份进行：必须先选择核算月份
  if (!query.salary_month) {
    ElMessage.warning('请先在筛选条件中选择要核算的工资月份')
    return
  }
  const month = query.salary_month
  // 二次确认：核算后该月工资锁定，禁止修改和删除
  try {
    await ElMessageBox.confirm(
      `确定要核算 ${month} 月份的全部工资记录吗？核算后该月工资将锁定，禁止修改和删除`,
      '工资核算确认',
      {
        type: 'warning',
        confirmButtonText: '确认核算',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--warning',
      },
    )
  } catch {
    return // 用户取消
  }
  try {
    const res = await salaryApi.settle(month)
    ElMessage.success(`核算完成，共核算 ${res.count} 条工资记录`)
    fetchData()
  } catch { /* 网络/数据库/业务错误已由 request 拦截器统一友好提示 */ }
}

onMounted(fetchData)
</script>

<template>
  <div class="page-container">
    <!-- 页面标题栏 -->
    <div class="page-header">
      <div class="header-icon">
        <el-icon :size="26"><Coin /></el-icon>
      </div>
      <div class="header-text">
        <h2>工资查询</h2>
        <p>查询和管理员工薪酬数据</p>
      </div>
      <div class="header-actions">
        <el-button v-if="canEdit" type="primary" icon="Plus" @click="openCreateDialog">
          新增工资
        </el-button>
      </div>
    </div>

    <!-- 内容卡片 -->
    <div class="page-card">
      <!-- 查询条件区 -->
      <div class="query-section">
        <div class="section-title">筛选条件</div>
        <el-form :inline="true" :model="query" class="query-form">
          <el-form-item label="工资字段">
            <el-select v-model="query.field" style="width: 130px">
              <el-option v-for="o in FIELD_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
            </el-select>
          </el-form-item>

          <el-form-item label="查询模式">
            <el-radio-group v-model="query.mode">
              <el-radio-button value="single">精确比较</el-radio-button>
              <el-radio-button value="range">区间范围</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <!-- 精确模式 -->
          <template v-if="query.mode === 'single'">
            <el-form-item label="运算符">
              <el-select v-model="query.operator" style="width: 120px">
                <el-option v-for="o in OP_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
              </el-select>
            </el-form-item>
            <el-form-item label="数值">
              <el-input-number v-model="query.value" :min="0" :precision="2" controls-position="right" placeholder="输入数值" />
            </el-form-item>
          </template>

          <!-- 范围模式 -->
          <template v-else>
            <el-form-item label="最小值">
              <el-input-number v-model="query.min_value" :min="0" :precision="2" controls-position="right" placeholder="下界" />
            </el-form-item>
            <el-form-item label="最大值">
              <el-input-number v-model="query.max_value" :min="0" :precision="2" controls-position="right" placeholder="上界" />
            </el-form-item>
          </template>

          <el-form-item label="月份">
            <el-date-picker v-model="query.salary_month" type="month" format="YYYY-MM" value-format="YYYY-MM"
                            placeholder="选择月份" clearable style="width: 140px" />
          </el-form-item>

          <el-form-item>
            <el-button type="primary" @click="handleQuery">查询</el-button>
            <el-button @click="handleReset">重置</el-button>
            <el-button type="success" plain @click="openSaveDialog">保存条件</el-button>
            <el-button type="warning" plain @click="savedDialogVisible = true">我的条件</el-button>
            <el-button @click="handleExport">导出 Excel</el-button>
          </el-form-item>
        </el-form>
      </div>

      <el-divider style="margin: 0 0 20px" />

      <!-- 结果区 -->
      <div class="result-section">
        <div class="result-header">
          <span class="section-title" style="margin-bottom: 0">查询结果（共 {{ total }} 条）</span>
          <el-button v-if="canEdit" type="warning" plain @click="handleSettle">
            核算当月工资
          </el-button>
        </div>
        <el-table
          :data="list"
          v-loading="loading"
          stripe
          @sort-change="handleSortChange"
          class="data-table"
        >
          <el-table-column prop="real_name" label="姓名" width="100" />
          <el-table-column prop="department" label="部门" width="120">
            <template #default="{ row }">{{ row.department || '-' }}</template>
          </el-table-column>
          <el-table-column prop="role_name" label="职位" width="100" />
          <el-table-column prop="salary_month" label="月份" width="100" sortable="custom" />
          <el-table-column prop="base_pay" label="基本工资" width="120" sortable="custom">
            <template #default="{ row }">{{ formatMoney(row.base_pay) }}</template>
          </el-table-column>
          <el-table-column prop="bonus" label="奖金" width="100">
            <template #default="{ row }">{{ formatMoney(row.bonus) }}</template>
          </el-table-column>
          <el-table-column prop="deduction" label="扣款" width="100">
            <template #default="{ row }">{{ formatMoney(row.deduction) }}</template>
          </el-table-column>
          <el-table-column prop="total" label="应发工资" width="120" sortable="custom">
            <template #default="{ row }">
              <strong>{{ formatMoney(row.total) }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="核算状态" width="100">
            <template #default="{ row }">
              <el-tag v-if="row.is_settled" type="warning" size="small">已核算</el-tag>
              <el-tag v-else type="info" size="small">待核算</el-tag>
            </template>
          </el-table-column>
          <el-table-column v-if="canEdit" label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <el-button type="primary" link size="small" @click="openEditDialog(row)">编辑</el-button>
              <el-button type="danger" link size="small" @click="handleDelete(row)">删除</el-button>
            </template>
          </el-table-column>
          <template #empty>
            <el-empty description="暂无符合条件的工资记录，请调整查询条件后重试" />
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
    </div>

    <!-- 保存/管理查询条件对话框 -->
    <el-dialog v-model="savedDialogVisible" title="我的常用查询条件" width="600px">
      <div class="save-row">
        <el-input v-model="savedName" placeholder="为当前查询条件命名" style="flex: 1" />
        <el-button type="primary" @click="saveCurrentQuery">保存当前条件</el-button>
      </div>
      <el-divider />
      <el-empty v-if="savedQueries.length === 0" description="暂无保存的查询条件" />
      <el-table v-else :data="savedQueries" stripe class="data-table">
        <el-table-column prop="name" label="条件名称" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="applySavedQuery(row)">应用</el-button>
            <el-button type="danger" link size="small" @click="deleteSavedQuery(row.name)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <!-- 新增/编辑工资对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogMode === 'create' ? '新增工资记录' : `编辑工资记录`"
      width="480px"
      :close-on-click-modal="false"
    >
      <el-form :model="form" label-width="90px">
        <template v-if="dialogMode === 'create'">
          <el-form-item label="员工" required>
            <el-select v-model="form.user_id" filterable placeholder="选择员工" style="width: 100%">
              <el-option
                v-for="u in userOptions"
                :key="u.id"
                :value="u.id"
                :label="`${u.real_name}（${u.department || '未分配部门'}）`"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="工资月份" required>
            <el-date-picker v-model="form.salary_month" type="month" format="YYYY-MM" value-format="YYYY-MM"
                            placeholder="选择月份" style="width: 100%" />
          </el-form-item>
        </template>
        <template v-else>
          <el-form-item label="员工">
            <el-input :model-value="editingRow?.real_name" disabled />
          </el-form-item>
          <el-form-item label="工资月份">
            <el-input :model-value="editingRow?.salary_month" disabled />
          </el-form-item>
        </template>
        <el-form-item label="基本工资">
          <el-input-number v-model="form.base_pay" :min="0" :precision="2" controls-position="right"
                           style="width: 100%" placeholder="基本工资" />
        </el-form-item>
        <el-form-item label="奖金">
          <el-input-number v-model="form.bonus" :min="0" :precision="2" controls-position="right"
                           style="width: 100%" placeholder="奖金" />
        </el-form-item>
        <el-form-item label="扣款">
          <el-input-number v-model="form.deduction" :min="0" :precision="2" controls-position="right"
                           style="width: 100%" placeholder="扣款" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">保存</el-button>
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
  .header-actions {
    margin-left: auto;
  }
}

.page-card {
  background: #fff;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 1px 3px rgba(0,0,0,.06);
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

.result-section {
  margin-top: 0;
}

// 结果区标题行：标题与操作按钮两端对齐
.result-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

// 表格统一样式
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
  // stripe 覆盖
  :deep(.el-table--striped .el-table__body tr.el-table__row--striped td) {
    background: #fafbfc;
  }
}

// 分页器样式
.data-pagination {
  margin-top: 20px;
  justify-content: flex-end;
  :deep(.el-pager li.is-active) { background: #4f6ef7; }
  :deep(.btn-prev), :deep(.btn-next) { border-radius: 6px; }
}

// 所有按钮圆角
:deep(.el-button) { border-radius: 6px; }

// 查询条件对话框
.save-row { display: flex; gap: 8px; margin-bottom: 16px; }
</style>
