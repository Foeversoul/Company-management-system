<script setup lang="ts">
import { useAppStore } from '@/stores/app'
import AppHeader from './AppHeader.vue'
import AppSidebar from './AppSidebar.vue'
import AppFooter from './AppFooter.vue'

const appStore = useAppStore()
</script>

<template>
  <el-container class="app-layout">
    <!-- 侧边栏 -->
    <el-aside :width="appStore.sidebarCollapsed ? '64px' : '232px'" class="app-aside">
      <AppSidebar />
    </el-aside>

    <!-- 右侧主体 -->
    <el-container class="app-body">
      <el-header class="app-topbar">
        <AppHeader />
      </el-header>
      <el-main class="app-content">
        <router-view v-slot="{ Component }">
          <transition name="page" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
      <AppFooter />
    </el-container>
  </el-container>
</template>

<style scoped lang="scss">
.app-layout {
  height: 100vh;
  overflow: hidden;
}

.app-aside {
  background: linear-gradient(180deg, #1e293b 0%, #0f172a 100%);
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
  flex-shrink: 0;
}

.app-body {
  flex-direction: column;
  min-width: 0;
}

.app-topbar {
  height: 56px;
  background: #ffffff;
  border-bottom: 1px solid #f1f5f9;
  padding: 0;
  flex-shrink: 0;
  z-index: 10;
}

.app-content {
  flex: 1;
  background: #f8fafc;
  padding: 20px;
  overflow-y: auto;
  overflow-x: hidden;
}

// 页面切换过渡
.page-enter-active,
.page-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.page-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.page-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}
</style>
