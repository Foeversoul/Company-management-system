import { ref, type Ref } from 'vue'

// 防抖组合式函数（用于输入框，避免频繁请求）
export function useDebounce(delay = 300): [Ref<boolean>, (fn: () => void) => void] {
  const pending = ref(false)
  let timer: ReturnType<typeof setTimeout> | null = null

  function debounce(fn: () => void) {
    if (timer) clearTimeout(timer)
    pending.value = true
    timer = setTimeout(() => {
      fn()
      pending.value = false
      timer = null
    }, delay)
  }

  return [pending, debounce]
}
