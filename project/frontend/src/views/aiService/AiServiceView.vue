<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { useAiServiceStore } from '@/stores/aiService'
import { aiServiceApi } from '@/api/aiService'
import type { AIProvider, SwitchLogItem } from '@/types/aiService'
import { PROVIDER_META } from '@/types/aiService'
import { formatTime } from '@/utils/format'

const store = useAiServiceStore()

// 切换历史
const history = ref<SwitchLogItem[]>([])
const historyLoading = ref(false)
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)

// 活跃提供商对应卡片颜色
const activeStyle = computed(() => {
  const map: Record<AIProvider, { icon: string; color: string; bg: string }> = {
    auto: { icon: 'Connection', color: '#4f6ef7', bg: '#eef1ff' },
    cloud: { icon: 'Sunny', color: '#f59e0b', bg: '#fff7e6' },
    dify: { icon: 'Files', color: '#10b981', bg: '#e6faf3' },
  }
  return map[store.activeProvider] || map.auto
})

const statusTag = computed(() => {
  // 与 PROVIDER_META.name 保持一致，避免同服务在不同区域显示不同名称
  const map: Record<string, { label: string; type: 'primary' | 'warning' | 'success' }> = {
    auto: { label: '智能路由', type: 'primary' },
    cloud: { label: '云端 AI', type: 'warning' },
    dify: { label: 'Dify 平台', type: 'success' },
  }
  return map[store.activeProvider] || map.auto
})

const statusLabel = (status: string) => {
  const map: Record<string, { label: string; type: 'success' | 'danger' | 'warning' | 'info' }> = {
    success: { label: '切换成功', type: 'success' },
    failed: { label: '切换失败', type: 'danger' },
    rolled_back: { label: '已回滚', type: 'warning' },
  }
  return map[status] || { label: status, type: 'info' }
}

const providerLabel = (p: string) => (PROVIDER_META[p as AIProvider]?.name || p)

// 一键切换
async function handleSwitch(target: AIProvider) {
  if (target === store.activeProvider) return
  const targetName = PROVIDER_META[target].name
  try {
    const result = await store.switchProvider(target)
    if (result?.switched) {
      ElMessage.success(`已切换到${targetName}`)
    }
    loadHistory()
  } catch {
    // 失败信息由请求拦截器统一提示，刷新状态以回显真实活跃提供商
    await store.loadStatus()
  }
}

// 加载切换历史
async function loadHistory() {
  historyLoading.value = true
  try {
    const data = await aiServiceApi.getSwitches(page.value, pageSize.value)
    history.value = data.items
    total.value = data.total
  } catch {
    // 历史查询失败不阻塞主流程
  } finally {
    historyLoading.value = false
  }
}

function handlePageChange(p: number) {
  page.value = p
  loadHistory()
}

onMounted(() => {
  store.loadStatus()
  loadHistory()
})
</script>

<template>
  <div class="page-container">
    <!-- 页面标题栏 -->
    <div class="page-header">
      <div class="header-icon">
        <el-icon :size="26"><Connection /></el-icon>
      </div>
      <div class="header-text">
        <h2>AI 服务管理</h2>
        <p>云端模型与 Dify 平台一键切换，切换过程不丢失对话上下文</p>
      </div>
    </div>

    <!-- 当前活跃服务状态 -->
    <div class="status-banner">
      <div class="status-icon" :style="{ background: activeStyle.bg, color: activeStyle.color }">
        <el-icon :size="28"><component :is="activeStyle.icon" /></el-icon>
      </div>
      <div class="status-info">
        <div class="status-line">
          <span class="status-label">当前活跃服务</span>
          <el-tag :type="statusTag.type" effect="dark" size="small">{{ statusTag.label }}</el-tag>
        </div>
        <div class="status-meta">
          <span>{{ PROVIDER_META[store.activeProvider]?.description }}</span>
          <template v-if="store.updatedBy">
            <el-divider direction="vertical" />
            <span>最后切换：{{ store.updatedBy }}</span>
            <span v-if="store.updatedAt">{{ formatTime(store.updatedAt) }}</span>
          </template>
        </div>
      </div>
      <el-button :loading="store.loading" circle plain @click="store.loadStatus()">
        <el-icon><Refresh /></el-icon>
      </el-button>
    </div>

    <!-- 内容卡片 -->
    <div class="page-card">
      <!-- 服务提供商列表 -->
      <div class="section-title">服务提供商</div>
      <div class="provider-grid">
        <div
          v-for="p in store.providers"
          :key="p.provider"
          class="provider-card"
          :class="{ active: p.provider === store.activeProvider }"
          @click="handleSwitch(p.provider)"
        >
          <div class="provider-head">
            <span class="provider-name">{{ p.name }}</span>
            <el-tag
              v-if="p.provider === store.activeProvider"
              type="success" size="small" effect="dark"
            >活跃</el-tag>
            <el-tag
              v-else-if="!p.available"
              type="danger" size="small" effect="plain"
            >不可用</el-tag>
            <el-tag v-else type="info" size="small" effect="plain">可切换</el-tag>
          </div>
          <p class="provider-desc">{{ p.description }}</p>
          <div class="provider-foot">
            <span class="availability" :class="p.available ? 'ok' : 'bad'">
              <span class="dot"></span>{{ p.available ? '服务正常' : '探测失败' }}
            </span>
            <span v-if="p.provider !== store.activeProvider" class="switch-hint">
              <el-icon><Switch /></el-icon>点击切换
            </span>
          </div>
        </div>
      </div>

      <!-- 切换历史 -->
      <div class="history-header">
        <span class="section-title">切换历史</span>
        <el-button size="small" @click="loadHistory">
          <el-icon><Refresh /></el-icon>刷新
        </el-button>
      </div>
      <el-table
        :data="history"
        v-loading="historyLoading"
        stripe
        class="data-table"
      >
        <el-table-column prop="operator_name" label="操作人" width="120" />
        <el-table-column label="切换前" width="140">
          <template #default="{ row }">{{ providerLabel(row.from_provider) }}</template>
        </el-table-column>
        <el-table-column label="切换后" width="140">
          <template #default="{ row }">{{ providerLabel(row.to_provider) }}</template>
        </el-table-column>
        <el-table-column label="结果" width="110">
          <template #default="{ row }">
            <el-tag :type="statusLabel(row.status).type" size="small" effect="plain">
              {{ statusLabel(row.status).label }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="reason" label="说明" min-width="200">
          <template #default="{ row }">
            <span v-if="row.reason" class="reason-text">{{ row.reason }}</span>
            <span v-else class="no-reason">-</span>
          </template>
        </el-table-column>
        <el-table-column label="时间" width="180">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
      <div class="pagination-wrap">
        <el-pagination
          background
          layout="prev, pager, next, total"
          :total="total"
          :page-size="pageSize"
          :current-page="page"
          @current-change="handlePageChange"
        />
      </div>
    </div>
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

// 当前活跃服务横幅
.status-banner {
  display: flex;
  align-items: center;
  gap: 16px;
  background: linear-gradient(135deg, #f8faff, #fff);
  border: 1px solid #e6ebff;
  border-radius: 12px;
  padding: 16px 20px;
  margin-bottom: 20px;
  .status-icon {
    width: 56px; height: 56px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .status-info { flex: 1; }
  .status-line {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 6px;
    .status-label { font-size: 17px; font-weight: 600; color: #1e293b; }
  }
  .status-meta {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    color: #94a3b8;
  }
}

.page-card {
  background: #fff;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 1px 3px rgba(0,0,0,.06);
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #334155;
  margin-bottom: 16px;
}

// 提供商卡片
.provider-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 28px;
}
.provider-card {
  border: 1px solid #e5e9f2;
  border-radius: 10px;
  padding: 16px;
  cursor: pointer;
  transition: all .2s ease;
  background: #fff;
  &:hover { border-color: #4f6ef7; box-shadow: 0 4px 12px rgba(79,110,247,.12); transform: translateY(-2px); }
  &.active {
    border-color: #4f6ef7;
    background: #f5f7ff;
    box-shadow: 0 2px 8px rgba(79,110,247,.15);
  }
  .provider-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
    .provider-name { font-size: 15px; font-weight: 600; color: #1e293b; }
  }
  .provider-desc {
    margin: 0 0 12px;
    font-size: 13px;
    color: #64748b;
    min-height: 36px;
    line-height: 1.5;
  }
  .provider-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    .availability {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      &.ok { color: #10b981; }
      &.bad { color: #f56c6c; }
      .dot {
        width: 7px; height: 7px;
        border-radius: 50%;
        background: currentColor;
      }
    }
    .switch-hint {
      display: flex;
      align-items: center;
      gap: 4px;
      font-size: 12px;
      color: #4f6ef7;
    }
  }
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  .section-title { margin-bottom: 16px; }
}

.data-table {
  :deep(.el-table__header-wrapper th) {
    background: #f8fafc;
    color: #475569;
    font-weight: 600;
    font-size: 13px;
    border-color: #f1f5f9;
  }
  :deep(.el-table__body-wrapper td) { border-color: #f1f5f9; }
  :deep(.el-table__body tr:hover > td) { background: #f1f5ff !important; }
  :deep(.el-table--striped .el-table__body tr.el-table__row--striped td) { background: #fafbfc; }
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.reason-text { color: #f56c6c; font-size: 12px; }
.no-reason { color: #c0c4cc; }
:deep(.el-button) { border-radius: 6px; }
</style>
