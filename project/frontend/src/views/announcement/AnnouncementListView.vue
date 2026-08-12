<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { announcementApi } from '@/api/announcement'
import { formatTime } from '@/utils/format'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
// 公告管理权限：finance/boss 可发布与变更状态（与后端语义一致）
const canManage = computed(() => userStore.isBoss || userStore.isFinance)

const announcements = ref<any[]>([])
const loading = ref(false)

// 状态文案与标签映射
const STATUS_META: Record<number, { label: string; type: 'info' | 'success' | 'danger' }> = {
  0: { label: '草稿', type: 'info' },
  1: { label: '已发布', type: 'success' },
  2: { label: '已下架', type: 'danger' },
}

async function loadList() {
  loading.value = true
  try {
    // 后端按角色区分：管理角色返回全部（含草稿/下架），员工仅返回已发布
    announcements.value = (await announcementApi.list()) as any[]
  } finally {
    loading.value = false
  }
}

// ========== 发布公告 ==========
const dialogVisible = ref(false)
const submitting = ref(false)
const form = ref({ title: '', content: '', department_scope: 'all' })

function openCreate() {
  form.value = { title: '', content: '', department_scope: 'all' }
  dialogVisible.value = true
}

function validateForm(): boolean {
  if (!form.value.title.trim()) { ElMessage.warning('请输入公告标题'); return false }
  if (!form.value.content.trim()) { ElMessage.warning('请输入公告内容'); return false }
  return true
}

async function handleCreate() {
  if (!validateForm()) return
  submitting.value = true
  try {
    const payload = {
      title: form.value.title.trim(),
      content: form.value.content.trim(),
      department_scope: form.value.department_scope,
      status: 1,
    }
    await announcementApi.create(payload)
    ElMessage.success('公告发布成功')
    dialogVisible.value = false
    loadList()
  } catch { /* 错误已由 request 拦截器统一提示 */ }
  finally { submitting.value = false }
}

// ========== 下架 / 重新发布 ==========
async function toggleStatus(row: any) {
  const next = row.status === 1 ? 2 : 1
  const action = next === 1 ? '重新发布' : '下架'
  try {
    await announcementApi.updateStatus(row.id, next)
    ElMessage.success(`公告已${action}`)
    loadList()
  } catch { /* 错误已由 request 拦截器统一提示 */ }
}

// ========== 查看详情 ==========
const detailVisible = ref(false)
const detail = ref<any>(null)

async function openDetail(row: any) {
  try {
    detail.value = await announcementApi.get(row.id)
    detailVisible.value = true
  } catch { /* 错误已由 request 拦截器统一提示 */ }
}

onMounted(loadList)
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div class="header-icon">
        <el-icon :size="26"><Bell /></el-icon>
      </div>
      <div class="header-text">
        <h2>公告中心</h2>
        <p>查看公司最新公告与制度通知</p>
      </div>
      <div class="header-actions">
        <el-button v-if="canManage" type="primary" icon="Plus" @click="openCreate">
          发布公告
        </el-button>
      </div>
    </div>

    <div class="page-card">
      <el-table :data="announcements" v-loading="loading" stripe class="data-table">
        <el-table-column prop="title" label="标题" min-width="240" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="title-link" @click="openDetail(row)">{{ row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="publish_time" label="发布时间" width="180">
          <template #default="{ row }">{{ formatTime(row.publish_time) }}</template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="STATUS_META[row.status]?.type || 'info'" effect="light" size="small">
              {{ STATUS_META[row.status]?.label || '未知' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column v-if="canManage" label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status !== 2" type="danger" link size="small" @click="toggleStatus(row)">
              下架
            </el-button>
            <el-button v-else type="success" link size="small" @click="toggleStatus(row)">
              重新发布
            </el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无公告" />
        </template>
      </el-table>
    </div>

    <!-- 发布公告对话框 -->
    <el-dialog v-model="dialogVisible" title="发布公告" width="560px" :close-on-click-modal="false">
      <el-form label-width="80px">
        <el-form-item label="标题" required>
          <el-input v-model="form.title" placeholder="请输入公告标题" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="内容" required>
          <el-input v-model="form.content" type="textarea" :rows="6" placeholder="请输入公告内容" />
        </el-form-item>
        <el-form-item label="可见范围">
          <el-select v-model="form.department_scope" style="width: 100%">
            <el-option label="全体员工" value="all" />
            <el-option label="管理层" value="管理层" />
            <el-option label="财务部" value="财务部" />
            <el-option label="技术部" value="技术部" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleCreate">发布</el-button>
      </template>
    </el-dialog>

    <!-- 公告详情对话框 -->
    <el-dialog v-model="detailVisible" title="公告详情" width="560px">
      <template v-if="detail">
        <h3 class="detail-title">{{ detail.title }}</h3>
        <div class="detail-meta">
          发布时间：{{ formatTime(detail.publish_time) }}
          · <el-tag :type="STATUS_META[detail.status]?.type || 'info'" effect="light" size="small">
            {{ STATUS_META[detail.status]?.label || '未知' }}
          </el-tag>
        </div>
        <el-divider />
        <div class="detail-content">{{ detail.content }}</div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.page-container { animation: fadeIn .4s ease; }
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
    display: flex; align-items: center; justify-content: center;
    color: #fff; flex-shrink: 0;
  }
  .header-text {
    h2 { margin: 0; font-size: 22px; font-weight: 600; color: #1e293b; }
    p { margin: 4px 0 0; font-size: 13px; color: #94a3b8; }
  }
  .header-actions { margin-left: auto; }
}
.page-card {
  background: #fff;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 1px 3px rgba(0,0,0,.06);
}
.title-link {
  color: #4f6ef7;
  cursor: pointer;
  &:hover { text-decoration: underline; }
}
.data-table {
  :deep(.el-table__header-wrapper th) {
    background: #f8fafc; color: #475569;
    font-weight: 600; font-size: 13px; border-color: #f1f5f9;
  }
  :deep(.el-table__body-wrapper td) { border-color: #f1f5f9; }
  :deep(.el-table__body tr:hover > td) { background: #f1f5ff !important; }
}
:deep(.el-button) { border-radius: 6px; }
.detail-title { margin: 0 0 8px; font-size: 18px; color: #1e293b; }
.detail-meta { font-size: 12px; color: #94a3b8; }
.detail-content {
  font-size: 14px;
  line-height: 1.8;
  color: #334155;
  white-space: pre-wrap;
}
</style>
