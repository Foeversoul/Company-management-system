import type { Directive, DirectiveBinding } from 'vue'
import { useUserStore } from '@/stores/user'

/**
 * v-permission 按钮级权限指令
 * 用法：v-permission="['boss', 'finance']" 表示仅 boss/finance 角色可见
 */
export const permissionDirective: Directive = {
  mounted(el: HTMLElement, binding: DirectiveBinding) {
    const { value } = binding
    const userStore = useUserStore()

    // 未传值或 boss 角色直接放行
    if (!value || value.length === 0 || userStore.isBoss) {
      return
    }

    // 角色不匹配则移除元素
    if (!value.includes(userStore.roleCode)) {
      el.parentNode?.removeChild(el)
    }
  },
}
