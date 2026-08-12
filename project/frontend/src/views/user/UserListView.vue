<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { userApi } from '@/api/user'
import { roleApi } from '@/api/role'
import PermissionButton from '@/components/auth/PermissionButton.vue'

// 用户列表状态
const users = ref<any[]>([])
const loading = ref(false)

// 角色列表（供新增/编辑时选择）
const roles = ref<any[]>([])
// role_id → role_name 映射，用于列表中显示角色名称
const roleNameMap = computed(() => {
  const m: Record<number, string> = {}
  roles.value.forEach((r) => (m[r.id] = r.role_name))
  return m
})

// 对话框状态（新增/编辑共用）
const dialogVisible = ref(false)
const isEdit = ref(false) // false=新增, true=编辑
const editingId = ref<number>(0)
const submitLoading = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  username: '',
  password: '',
  role_id: undefined as number | undefined,
  real_name: '',
  department: '',
  status: 1,
})

// 新增模式校验规则
const createRules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { max: 64, message: '用户名不超过 64 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 128, message: '密码长度 6-128 个字符', trigger: 'blur' },
  ],
  role_id: [{ required: true, message: '请选择角色', trigger: 'change' }],
  real_name: [
    { required: true, message: '请输入姓名', trigger: 'blur' },
    { max: 64, message: '姓名不超过 64 个字符', trigger: 'blur' },
  ],
}

// 编辑模式校验规则（无密码字段，username 不可改）
const editRules: FormRules = {
  role_id: [{ required: true, message: '请选择角色', trigger: 'change' }],
  real_name: [
    { required: true, message: '请输入姓名', trigger: 'blur' },
    { max: 64, message: '姓名不超过 64 个字符', trigger: 'blur' },
  ],
}

// 当前模式使用的校验规则
const rules = computed(() => (isEdit.value ? editRules : createRules))
const dialogTitle = computed(() => (isEdit.value ? '编辑用户' : '新增用户'))

/** 加载用户列表 */
async function loadUsers() {
  loading.value = true
  try {
    users.value = (await userApi.list()) as any[]
  } finally {
    loading.value = false
  }
}

/** 加载角色列表 */
async function loadRoles() {
  try {
    roles.value = (await roleApi.list()) as any[]
  } catch {
    ElMessage.error('角色列表加载失败')
  }
}

/** 打开新增对话框 */
function openCreateDialog() {
  isEdit.value = false
  resetForm()
  dialogVisible.value = true
}

/** 打开编辑对话框，回填用户数据 */
function openEditDialog(row: any) {
  isEdit.value = true
  editingId.value = row.id
  form.username = row.username
  form.password = ''
  form.role_id = row.role_id
  form.real_name = row.real_name
  form.department = row.department || ''
  form.status = row.status
  dialogVisible.value = true
}

/** 重置表单 */
function resetForm() {
  form.username = ''
  form.password = ''
  form.role_id = undefined
  form.real_name = ''
  form.department = ''
  form.status = 1
  formRef.value?.clearValidate()
}

/** 提交表单（新增/编辑统一入口） */
async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitLoading.value = true
  try {
    if (isEdit.value) {
      // 编辑模式：仅提交可修改字段
      await userApi.update(editingId.value, {
        real_name: form.real_name,
        role_id: form.role_id,
        department: form.department || undefined,
        status: form.status,
      })
      ElMessage.success('更新成功')
    } else {
      // 新增模式
      await userApi.create({
        username: form.username,
        password: form.password,
        role_id: form.role_id,
        real_name: form.real_name,
        department: form.department || undefined,
      })
      ElMessage.success('用户创建成功')
    }
    dialogVisible.value = false
    await loadUsers()
  } catch (err: any) {
    ElMessage.error(err?.message || '操作失败，请重试')
  } finally {
    submitLoading.value = false
  }
}

/** 删除用户（二次确认） */
async function handleDelete(row: any) {
  try {
    await ElMessageBox.confirm(
      `确定要删除用户「${row.real_name}（${row.username}）」吗？此操作不可恢复。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' },
    )
  } catch {
    return // 用户取消
  }

  try {
    await userApi.delete(row.id)
    ElMessage.success('用户删除成功')
    await loadUsers()
  } catch (err: any) {
    ElMessage.error(err?.message || '删除失败，请重试')
  }
}

onMounted(() => {
  loadUsers()
  loadRoles()
})
</script>

<template>
  <div class="page-container">
    <!-- 页面标题栏 -->
    <div class="page-header">
      <div class="header-icon">
        <el-icon :size="26"><UserFilled /></el-icon>
      </div>
      <div class="header-text">
        <h2>用户管理</h2>
        <p>管理系统用户账号与角色权限</p>
      </div>
    </div>

    <!-- 内容卡片 -->
    <div class="page-card">
      <div class="card-header">
        <span class="section-title">用户列表</span>
        <PermissionButton :roles="['boss']" type="primary" @click="openCreateDialog">
          新增用户
        </PermissionButton>
      </div>

      <el-table
        :data="users"
        v-loading="loading"
        stripe
        class="data-table"
      >
        <el-table-column prop="username" label="用户名" width="120" />
        <el-table-column prop="real_name" label="姓名" width="100" />
        <el-table-column label="角色" width="100">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ roleNameMap[row.role_id] || '未知' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="department" label="部门" />
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{ row }">
            <el-tag
              :type="row.status === 1 ? 'success' : 'danger'"
              size="small"
              effect="plain"
            >
              {{ row.status === 1 ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openEditDialog(row)">
              编辑
            </el-button>
            <el-button type="danger" link size="small" @click="handleDelete(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新增/编辑用户对话框 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="480px" @closed="resetForm">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="form.username"
            placeholder="请输入登录用户名"
            maxlength="64"
            :disabled="isEdit"
          />
        </el-form-item>
        <el-form-item v-if="!isEdit" label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            placeholder="6-128 位密码"
            maxlength="128"
          />
        </el-form-item>
        <el-form-item label="姓名" prop="real_name">
          <el-input v-model="form.real_name" placeholder="请输入真实姓名" maxlength="64" />
        </el-form-item>
        <el-form-item label="角色" prop="role_id">
          <el-select v-model="form.role_id" placeholder="请选择角色" style="width: 100%">
            <el-option
              v-for="r in roles"
              :key="r.id"
              :label="r.role_name"
              :value="r.id"
            >
              <span>{{ r.role_name }}</span>
              <span class="role-desc">{{ r.description }}</span>
            </el-option>
          </el-select>
        </el-form-item>
        <el-form-item label="部门" prop="department">
          <el-input v-model="form.department" placeholder="选填，如：技术部" maxlength="64" />
        </el-form-item>
        <el-form-item v-if="isEdit" label="状态" prop="status">
          <el-switch
            v-model="form.status"
            :active-value="1"
            :inactive-value="0"
            active-text="启用"
            inactive-text="禁用"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitLoading" @click="handleSubmit">
          确定
        </el-button>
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

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #334155;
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
  :deep(.el-table--striped .el-table__body tr.el-table__row--striped td) {
    background: #fafbfc;
  }
}

// 所有按钮圆角
:deep(.el-button) { border-radius: 6px; }

.role-desc {
  margin-left: 8px;
  font-size: 12px;
  color: #94a3b8;
}
</style>
