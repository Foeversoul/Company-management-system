<script setup lang="ts">
import { User, ArrowDown, SwitchButton, HomeFilled } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { useAuth } from '@/composables/useAuth'

const userStore = useUserStore()
const { logout } = useAuth()
</script>

<template>
  <div class="header">
    <div class="header-left">
      <!-- 面包屑 -->
      <div class="breadcrumb">
        <el-icon size="14"><HomeFilled /></el-icon>
        <span class="breadcrumb-sep">/</span>
        <span class="breadcrumb-text">公司管理系统</span>
      </div>
    </div>

    <div class="header-right">
      <!-- 用户信息 -->
      <el-dropdown trigger="click">
        <div class="user-avatar">
          <el-avatar size="32" :icon="User" />
          <div class="user-meta">
            <span class="user-name">{{ userStore.realName }}</span>
            <span class="user-role">{{ userStore.roleName }}</span>
          </div>
          <el-icon size="12" class="arrow"><ArrowDown /></el-icon>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item disabled>
              <div class="dropdown-user-info">
                <span class="dropdown-name">{{ userStore.realName }}</span>
                <el-tag size="small" type="info" effect="plain">
                  {{ userStore.roleName }}
                </el-tag>
              </div>
            </el-dropdown-item>
            <el-dropdown-item divided @click="logout">
              <el-icon><SwitchButton /></el-icon>
              退出登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<style scoped lang="scss">
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 100%;
  padding: 0 20px;
}

.header-left {
  display: flex;
  align-items: center;
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #64748b;
  font-size: 13px;
}

.breadcrumb-sep {
  color: #cbd5e1;
}

.breadcrumb-text {
  color: #334155;
  font-weight: 500;
}

.header-right {
  display: flex;
  align-items: center;
}

.user-avatar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 12px 4px 4px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s ease;

  &:hover {
    background: #f1f5f9;
  }
}

.user-meta {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}

.user-name {
  font-size: 14px;
  font-weight: 500;
  color: #1e293b;
}

.user-role {
  font-size: 12px;
  color: #94a3b8;
}

.arrow {
  color: #94a3b8;
  margin-left: 2px;
}

.dropdown-user-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dropdown-name {
  font-weight: 500;
}
</style>
