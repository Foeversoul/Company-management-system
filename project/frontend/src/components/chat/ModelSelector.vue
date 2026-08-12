<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import { useAiServiceStore } from '@/stores/aiService'
import { useUserStore } from '@/stores/user'
import { aiServiceApi } from '@/api/aiService'
import { PROVIDER_META } from '@/types/aiService'
import type { AIProvider, ProviderInfo } from '@/types/aiService'

const router = useRouter()
const aiService = useAiServiceStore()
const userStore = useUserStore()

// 当前用户最近成功切换过的提供商（去重、排除当前活跃），用于快速回切
const recent = ref<AIProvider[]>([])

// 后端未返回前的兜底提供商列表（可用性以 store.providers 为准）
const defaultProviders = computed<ProviderInfo[]>(() =>
  (Object.keys(PROVIDER_META) as AIProvider[]).map((p) => ({
    provider: p,
    name: PROVIDER_META[p].name,
    description: PROVIDER_META[p].description,
    available: true,
  })),
)

// 提供商列表：优先后端实时可用性，兜底默认表
const providers = computed(() =>
  aiService.providers.length ? aiService.providers : defaultProviders.value,
)

const activeProvider = computed(() => aiService.activeProvider)
const activeName = computed(() => PROVIDER_META[activeProvider.value]?.name || activeProvider.value)

// 触发元素 tag 颜色映射（与全局服务色系一致）
const tagType = computed(() => {
  const map: Record<AIProvider, 'primary' | 'warning' | 'success'> = {
    auto: 'primary',
    cloud: 'warning',
    dify: 'success',
  }
  return map[activeProvider.value]
})

// 加载当前用户"最近使用"的提供商
async function loadRecent() {
  try {
    const data = await aiServiceApi.getSwitches(1, 20, userStore.userId)
    recent.value = data.items
      .filter((it) => it.status === 'success' && it.to_provider !== activeProvider.value)
      .map((it) => it.to_provider)
      .filter((v, i, arr) => arr.indexOf(v) === i) // 去重保序
      .slice(0, 3)
  } catch {
    recent.value = []
  }
}

// 切换 AI 服务（全局生效），并给出明确状态反馈
async function handleCommand(command: string) {
  // 管理入口命令
  if (command === 'manage') {
    goManage()
    return
  }
  const target = command as AIProvider
  if (aiService.switching || target === activeProvider.value) return
  const targetName = PROVIDER_META[target]?.name || target
  try {
    const result = await aiService.switchProvider(target)
    if (result?.switched) {
      ElMessage.success(`已切换到${targetName}`)
    } else if (result) {
      // 未发生切换（已在目标 / 目标不可用），回显后端说明
      ElMessage.warning(result.message)
    }
    await loadRecent()
  } catch {
    // 失败信息由请求拦截器统一提示，刷新状态回显真实活跃提供商
    await aiService.loadStatus()
  }
}

// 跳转 AI 服务管理页（仅 Boss）
function goManage() {
  router.push('/ai-service')
}

onMounted(() => {
  loadRecent()
})
</script>

<template>
  <el-dropdown trigger="click" :disabled="aiService.switching" @command="handleCommand">
    <span class="provider-trigger" :class="`provider-trigger--${activeProvider}`">
      <el-icon v-if="aiService.switching" class="is-loading"><Loading /></el-icon>
      <el-tag :type="tagType" size="small" effect="light">
        {{ activeName }}
      </el-tag>
      <el-icon class="arrow"><ArrowDown /></el-icon>
    </span>
    <template #dropdown>
      <el-dropdown-menu>
        <!-- AI 服务提供商列表 -->
        <el-dropdown-item
          v-for="p in providers"
          :key="p.provider"
          :command="p.provider"
          :disabled="!p.available || p.provider === activeProvider"
        >
          <div class="provider-item">
            <div class="provider-name">
              <span class="dot" :class="p.available ? `dot-${p.provider}` : 'dot-off'" />
              {{ p.name }}
              <el-tag v-if="p.provider === activeProvider" size="small" type="success" effect="plain">当前</el-tag>
            </div>
            <div class="provider-desc">{{ p.description }}</div>
            <div class="provider-meta">
              <span class="availability" :class="p.available ? 'ok' : 'bad'">
                {{ p.available ? '服务正常' : '不可用' }}
              </span>
              <span v-if="!p.available" class="unavailable">切换已禁用</span>
            </div>
          </div>
        </el-dropdown-item>

        <!-- 最近使用：快速回切之前用过的服务 -->
        <template v-if="recent.length > 0">
          <el-dropdown-item divided disabled>
            <span class="history-label">最近使用</span>
          </el-dropdown-item>
          <el-dropdown-item v-for="t in recent" :key="t" :command="t" :disabled="t === activeProvider">
            <span class="history-item">
              <el-icon><Clock /></el-icon>
              {{ PROVIDER_META[t]?.name || t }}
            </span>
          </el-dropdown-item>
        </template>

        <!-- 管理入口（仅 Boss） -->
        <el-dropdown-item v-if="userStore.isBoss" divided command="manage">
          <span class="history-item">
            <el-icon><Connection /></el-icon>
            AI 服务管理
          </span>
        </el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>

<style scoped lang="scss">
.provider-trigger {
  display: flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 6px;
  transition: background .2s;
  &:hover { background: #f5f7fa; }
  .arrow { font-size: 12px; color: #909399; }
}
.provider-item {
  padding: 4px 0;
  .provider-name {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 14px;
    .el-tag { margin-left: 2px; }
  }
  .provider-desc {
    font-size: 12px;
    color: #909399;
    margin: 2px 0;
  }
  .provider-meta {
    font-size: 12px;
    color: #c0c4cc;
    display: flex;
    gap: 12px;
    .availability {
      &.ok { color: #10b981; }
      &.bad { color: #f56c6c; }
    }
    .unavailable { color: #f56c6c; }
  }
}
.dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  display: inline-block;
  &.dot-auto { background: #4f6ef7; }
  &.dot-cloud { background: #f59e0b; }
  &.dot-dify { background: #10b981; }
  &.dot-off { background: #dcdfe6; }
}
.history-label {
  font-size: 12px;
  color: #909399;
}
.history-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}
</style>
