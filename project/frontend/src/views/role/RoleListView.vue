<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { roleApi } from '@/api/role'
import type { Permission, RoleListItem } from '@/types/permission'

// ========== 角色列表状态 ==========
const roles = ref<RoleListItem[]>([])
const loading = ref(false)

// 内置角色：不可删除
const BUILTIN_ROLE_CODES = ['boss', 'finance', 'employee']

// ========== 新增/编辑弹窗状态 ==========
const formVisible = ref(false)
const formMode = ref<'create' | 'edit'>('create')
const formLoading = ref(false)
const form = reactive({
  role_code: '',
  role_name: '',
  description: '',
})

// ========== 权限配置面板状态 ==========
const allPermissions = ref<Permission[]>([])
const dialogVisible = ref(false)
const currentRole = ref<RoleListItem | null>(null)
const submitLoading = ref(false)
const checkedIds = ref<number[]>([])

// 权限模块分组：permission_code 前缀 → 中文模块名
const PERMISSION_GROUPS: Record<string, string> = {
  user: '用户管理',
  salary: '工资管理',
  announcement: '公告管理',
  chat: 'AI 对话',
  audit: '审计日志',
}

// 固定分组展示顺序
const GROUP_ORDER = ['user', 'salary', 'announcement', 'chat', 'audit']

/** 全量权限按模块分组 */
const groupedPermissions = computed(() => {
  const map = new Map<string, Permission[]>()
  allPermissions.value.forEach((p) => {
    const key = String(p.permission_code).split(':')[0]
    if (!map.has(key)) map.set(key, [])
    map.get(key)!.push(p)
  })
  return GROUP_ORDER.filter((key) => map.has(key)).map((key) => ({
    label: PERMISSION_GROUPS[key] || key,
    items: map.get(key)!,
  }))
})

/** 已勾选权限数量（实时预览） */
const checkedCount = computed(() => checkedIds.value.length)

/** 加载角色列表 */
async function loadRoles() {
  loading.value = true
  try {
    roles.value = await roleApi.list()
  } catch (err: any) {
    ElMessage.error(err?.message || '角色列表加载失败')
  } finally {
    loading.value = false
  }
}

// ========== 新增 / 编辑角色 ==========
function openCreateDialog() {
  formMode.value = 'create'
  form.role_code = ''
  form.role_name = ''
  form.description = ''
  formVisible.value = true
}

function openEditDialog(row: RoleListItem) {
  formMode.value = 'edit'
  currentRole.value = row
  form.role_code = row.role_code
  form.role_name = row.role_name
  form.description = row.description || ''
  formVisible.value = true
}

async function handleSubmit() {
  if (!form.role_name.trim()) {
    ElMessage.warning('请输入角色名称')
    return
  }
  if (formMode.value === 'create' && !/^[a-z][a-z0-9_]{1,31}$/.test(form.role_code.trim())) {
    ElMessage.warning('角色编码需以小写字母开头，仅含小写字母/数字/下划线')
    return
  }
  formLoading.value = true
  try {
    if (formMode.value === 'create') {
      await roleApi.create({
        role_code: form.role_code.trim(),
        role_name: form.role_name.trim(),
        description: form.description.trim() || null,
      })
      ElMessage.success('角色创建成功')
    } else {
      await roleApi.update(currentRole.value?.id ?? 0, {
        role_name: form.role_name.trim(),
        description: form.description.trim() || null,
      })
      ElMessage.success('角色修改成功')
    }
    formVisible.value = false
    loadRoles()
  } catch (err: any) {
    ElMessage.error(err?.message || '保存失败，请重试')
  } finally {
    formLoading.value = false
  }
}

// ========== 删除角色（二次确认） ==========
async function handleDelete(row: RoleListItem) {
  try {
    const hint = row.user_count > 0
      ? `该角色下存在 ${row.user_count} 个用户，删除前需先调整这些用户的角色。`
      : '删除后该角色的权限配置将一并移除，此操作不可撤销。'
    await ElMessageBox.confirm(
      `确定要删除角色「${row.role_name}」（${row.role_code}）吗？${hint}`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger' },
    )
    await roleApi.remove(row.id)
    ElMessage.success(`角色「${row.role_name}」已删除`)
    loadRoles()
  } catch (err: any) {
    // 用户取消或后端业务错误（内置角色/有用户）均在此提示
    if (err?.message) ElMessage.error(err.message)
  }
}

// ========== 权限配置 ==========
/** 打开配置权限对话框：并行加载全部权限与角色当前权限 */
async function openAssignDialog(row: RoleListItem) {
  currentRole.value = row
  checkedIds.value = []
  dialogVisible.value = true
  try {
    const [perms, current] = await Promise.all([
      roleApi.listPermissions(),
      roleApi.getPermissions(row.id),
    ])
    allPermissions.value = perms
    checkedIds.value = current.map((p) => p.id)
  } catch (err: any) {
    ElMessage.error(err?.message || '权限数据加载失败')
    dialogVisible.value = false
  }
}

/** 勾选 / 清空当前模块的全部权限 */
function toggleGroup(items: Permission[], checked: boolean) {
  const ids = items.map((p) => p.id)
  const set = new Set(checkedIds.value)
  if (checked) {
    ids.forEach((id) => set.add(id))
  } else {
    ids.forEach((id) => set.delete(id))
  }
  checkedIds.value = Array.from(set)
}

/** 提交权限分配（全量替换，保存后实时生效） */
async function handleAssign() {
  submitLoading.value = true
  try {
    await roleApi.assign(currentRole.value!.id, checkedIds.value)
    ElMessage.success(`角色「${currentRole.value!.role_name}」权限已更新，该角色下所有用户无需重新登录即可生效`)
    dialogVisible.value = false
    loadRoles()
  } catch (err: any) {
    ElMessage.error(err?.message || '权限分配失败，请重试')
  } finally {
    submitLoading.value = false
  }
}

onMounted(loadRoles)
</script>

<template>
  <div class="page-container">
    <!-- 页面标题栏 -->
    <div class="page-header">
      <div class="header-icon">
        <el-icon :size="26"><Lock /></el-icon>
      </div>
      <div class="header-text">
        <h2>角色权限</h2>
        <p>管理角色及其功能访问权限（权限变更将影响该角色下所有用户）</p>
      </div>
    </div>

    <!-- 内容卡片 -->
    <div class="page-card">
      <div class="card-header">
        <span class="section-title">角色列表</span>
        <el-button type="primary" @click="openCreateDialog">
          <el-icon style="margin-right: 4px"><Plus /></el-icon>新增角色
        </el-button>
      </div>

      <el-table :data="roles" v-loading="loading" stripe class="data-table">
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column label="角色编码" width="120">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ row.role_code }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="role_name" label="角色名称" width="120" />
        <el-table-column prop="description" label="角色描述" min-width="180" show-overflow-tooltip />
        <el-table-column label="权限状态" width="130">
          <template #default="{ row }">
            <el-tag size="small" :type="row.permission_count > 0 ? 'success' : 'info'" effect="light">
              {{ row.permission_count }} 项权限
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="用户数" width="80">
          <template #default="{ row }">{{ row.user_count }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="openEditDialog(row)">编辑</el-button>
            <el-button type="primary" link size="small" @click="openAssignDialog(row)">配置权限</el-button>
            <el-button v-if="!BUILTIN_ROLE_CODES.includes(row.role_code)" type="danger" link size="small"
                       @click="handleDelete(row)">删除</el-button>
            <el-tooltip v-else content="内置角色不可删除">
              <el-button type="info" link size="small" disabled>删除</el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新增 / 编辑角色对话框 -->
    <el-dialog
      v-model="formVisible"
      :title="formMode === 'create' ? '新增角色' : '编辑角色'"
      width="480px"
      destroy-on-close
    >
      <el-form :model="form" label-width="90px">
        <el-form-item label="角色编码" required>
          <el-input
            v-model="form.role_code"
            :disabled="formMode === 'edit'"
            placeholder="小写字母开头，如 hr / operator"
            maxlength="32"
            show-word-limit
          />
          <div class="form-tip" v-if="formMode === 'edit'">角色编码为系统稳定标识，创建后不可修改</div>
        </el-form-item>
        <el-form-item label="角色名称" required>
          <el-input v-model="form.role_name" placeholder="如：人事、运营" maxlength="64" />
        </el-form-item>
        <el-form-item label="角色描述">
          <el-input v-model="form.description" type="textarea" :rows="3" maxlength="255" show-word-limit
                    placeholder="简要说明该角色的职责与权限范围" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="formLoading" @click="handleSubmit">保存</el-button>
      </template>
    </el-dialog>

    <!-- 配置权限对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="currentRole ? `配置权限：${currentRole.role_name}（${currentRole.role_code}）` : '配置权限'"
      width="640px"
      destroy-on-close
    >
      <div class="perm-tip">
        <el-icon style="vertical-align: -2px; margin-right: 4px"><Warning /></el-icon>
        <b>权限变更将影响该角色下所有用户</b>（当前 {{ currentRole?.user_count ?? 0 }} 个用户），
        保存后<b>全量覆盖</b>原有权限配置，无需用户重新登录即可生效。
      </div>

      <div class="perm-count">
        已勾选 <b>{{ checkedCount }}</b> 项 / 共 {{ allPermissions.length }} 项
      </div>

      <div v-for="group in groupedPermissions" :key="group.label" class="perm-group">
        <div class="group-header">
          <span class="group-label">{{ group.label }}</span>
          <el-button link type="primary" size="small" @click="toggleGroup(group.items, true)">
            全选
          </el-button>
          <el-button link type="danger" size="small" @click="toggleGroup(group.items, false)">
            清空
          </el-button>
        </div>
        <el-checkbox-group v-model="checkedIds" class="group-items">
          <el-checkbox
            v-for="p in group.items"
            :key="p.id"
            :value="p.id"
            class="perm-checkbox"
          >
            <div class="perm-item">
              <span class="perm-name">{{ p.permission_name }}</span>
              <span class="perm-code">{{ p.permission_code }}</span>
            </div>
          </el-checkbox>
        </el-checkbox-group>
      </div>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitLoading" @click="handleAssign">
          保存配置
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
}

.form-tip {
  margin-top: 4px;
  font-size: 12px;
  color: #94a3b8;
}

// 权限分组面板
.perm-tip {
  margin-bottom: 12px;
  padding: 10px 14px;
  background: #fff7e6;
  border-radius: 8px;
  font-size: 13px;
  color: #ad6800;
  border: 1px solid #ffe7ba;
  b { color: #e6a23c; }
}

.perm-count {
  margin-bottom: 12px;
  padding: 8px 14px;
  background: #f0f4ff;
  border-radius: 8px;
  font-size: 13px;
  color: #475569;
  border: 1px solid #dbe4ff;
  b { color: #4f6ef7; }
}

.perm-group {
  margin-bottom: 18px;
  .group-header {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-bottom: 8px;
    .group-label {
      font-size: 14px;
      font-weight: 600;
      color: #334155;
      flex: 1;
    }
  }
  .group-items {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 24px;
    padding: 10px 12px;
    background: #f8fafc;
    border-radius: 8px;
  }
}

.perm-checkbox {
  height: auto;
  :deep(.el-checkbox__label) {
    display: inline-flex;
  }
}

.perm-item {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
  .perm-name { font-size: 13px; color: #334155; }
  .perm-code { font-size: 11px; color: #94a3b8; }
}
</style>
