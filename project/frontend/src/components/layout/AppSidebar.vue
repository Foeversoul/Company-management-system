<script setup lang="ts">
import { computed } from 'vue'
import { DataBoard, DArrowLeft, DArrowRight } from '@element-plus/icons-vue'
import { menuItems } from '@/config/menu'
import { useUserStore } from '@/stores/user'
import { useAppStore } from '@/stores/app'
import { useRoute } from 'vue-router'

const userStore = useUserStore()
const appStore = useAppStore()
const route = useRoute()

const visibleMenus = computed(() =>
  menuItems.filter((item) => {
    if (!item.permission || item.permission.length === 0) return true
    return item.permission.includes(userStore.roleCode)
  })
)
</script>

<template>
  <div class="sidebar">
    <!-- Logo 区域 -->
    <div class="sidebar-logo">
      <div class="logo-icon">
        <el-icon size="22"><DataBoard /></el-icon>
      </div>
      <transition name="fade">
        <span v-if="!appStore.sidebarCollapsed" class="logo-text">智慧管理</span>
      </transition>
    </div>

    <!-- 导航菜单 -->
    <el-menu
      :default-active="route.path"
      :collapse="appStore.sidebarCollapsed"
      :collapse-transition="false"
      router
      class="sidebar-menu"
    >
      <el-menu-item
        v-for="item in visibleMenus"
        :key="item.path"
        :index="item.path"
        class="menu-item"
      >
        <el-icon size="18"><component :is="item.icon" /></el-icon>
        <span>{{ item.title }}</span>
      </el-menu-item>
    </el-menu>

    <!-- 底部折叠按钮 -->
    <div class="sidebar-footer">
      <el-tooltip
        :content="appStore.sidebarCollapsed ? '展开菜单' : '收起菜单'"
        placement="right"
      >
        <div class="collapse-trigger" @click="appStore.toggleSidebar">
          <el-icon size="16" class="collapse-icon">
            <DArrowLeft v-if="!appStore.sidebarCollapsed" />
            <DArrowRight v-else />
          </el-icon>
        </div>
      </el-tooltip>
    </div>
  </div>
</template>

<style scoped lang="scss">
.sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
  user-select: none;
}

// Logo
.sidebar-logo {
  height: 56px;
  display: flex;
  align-items: center;
  padding: 0 18px;
  gap: 10px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  flex-shrink: 0;
}

.logo-icon {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #6366f1, #4f6ef7);
  border-radius: 8px;
  color: #fff;
  flex-shrink: 0;
}

.logo-text {
  font-size: 16px;
  font-weight: 600;
  color: #e2e8f0;
  white-space: nowrap;
  overflow: hidden;
}

// 菜单
.sidebar-menu {
  flex: 1;
  border-right: none;
  background: transparent;
  padding: 12px 8px;
  overflow-y: auto;
  overflow-x: hidden;

  :deep(.el-menu-item) {
    height: 42px;
    line-height: 42px;
    margin-bottom: 2px;
    border-radius: 8px;
    color: #94a3b8;
    font-size: 14px;
    transition: all 0.2s ease;

    &:hover {
      color: #e2e8f0;
      background: rgba(255, 255, 255, 0.06);
    }

    &.is-active {
      color: #ffffff;
      background: linear-gradient(135deg, rgba(99, 102, 241, 0.3), rgba(79, 110, 247, 0.3));
      font-weight: 500;

      &::before {
        content: '';
        position: absolute;
        left: 0;
        top: 50%;
        transform: translateY(-50%);
        width: 3px;
        height: 20px;
        background: #6366f1;
        border-radius: 0 3px 3px 0;
      }
    }

    .el-icon {
      font-size: 18px;
    }
  }

  // 折叠模式
  :deep(.el-menu--collapse) {
    width: 64px;

    .el-menu-item {
      padding: 0 !important;
      justify-content: center;
    }
  }
}

// 底部折叠按钮
.sidebar-footer {
  padding: 12px 8px;
  border-top: 1px solid rgba(255, 255, 255, 0.06);
  flex-shrink: 0;
}

.collapse-trigger {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  border-radius: 8px;
  cursor: pointer;
  color: #64748b;
  transition: all 0.2s ease;

  &:hover {
    color: #e2e8f0;
    background: rgba(255, 255, 255, 0.06);
  }
}

.collapse-icon {
  transition: transform 0.3s ease;
}

// 过渡
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
