import { defineStore } from 'pinia'
import { ref } from 'vue'
import { storage } from '@/utils/storage'

// 应用全局状态：侧边栏折叠、主题
export const useAppStore = defineStore('app', () => {
  const sidebarCollapsed = ref<boolean>(storage.get('sidebar_collapsed') || false)

  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value
    storage.set('sidebar_collapsed', sidebarCollapsed.value)
  }

  return { sidebarCollapsed, toggleSidebar }
})
