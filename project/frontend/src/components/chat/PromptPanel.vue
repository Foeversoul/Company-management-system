<script setup lang="ts">
import { ref } from 'vue'

// 对应四类知识库文档的快捷提示词
interface PromptCategory {
  key: string
  title: string
  icon: string
  color: string
  prompts: string[]
}

const categories: PromptCategory[] = [
  {
    key: 'hr',
    title: '人事制度',
    icon: 'User',
    color: '#409eff',
    prompts: [
      '我的年假有多少天？如何申请年假？',
      '请病假需要什么证明材料？',
      '公司晋升通道有哪些？晋升条件是什么？',
      '婚假可以休多少天？什么条件算晚婚？',
      '辞职需要提前多久通知？离职流程是怎样的？',
    ],
  },
  {
    key: 'salary',
    title: '薪酬管理',
    icon: 'Money',
    color: '#67c23a',
    prompts: [
      '我的工资由哪些部分组成？',
      '公司多久发一次工资？每月几号发薪？',
      '绩效奖金是怎么计算的？',
      '年终奖什么时候发放？标准是什么？',
      '出差有什么补贴标准？',
    ],
  },
  {
    key: 'finance',
    title: '财务报销',
    icon: 'Document',
    color: '#e6a23c',
    prompts: [
      '差旅费怎么报销？有什么标准？',
      '报销流程是怎样的？需要谁审批？',
      '发票粘贴有什么要求？哪些票据不能报销？',
      '招待费的标准是多少？需要提前申请吗？',
      '如何申请备用金或差旅借款？',
    ],
  },
  {
    key: 'admin',
    title: '行政管理',
    icon: 'OfficeBuilding',
    color: '#909399',
    prompts: [
      '怎么申请办公用品？多久能领到？',
      '怎么预约会议室？需要提前多久？',
      '公司公告在哪里查看？如何发布公告？',
      '访客来访需要怎么登记？',
      '工卡丢了怎么补办？',
    ],
  },
]

const activeCategory = ref<string>(categories[0].key)

const emit = defineEmits<{
  select: [text: string]
}>()

function onSelectPrompt(text: string) {
  emit('select', text)
}
</script>

<template>
  <div class="prompt-panel">
    <!-- 头部标题 -->
    <div class="panel-header">
      <el-icon size="20"><ChatLineRound /></el-icon>
      <span>快捷提示 — 点击问题即可快速提问</span>
    </div>

    <!-- 分类标签 -->
    <div class="category-tabs">
      <div
        v-for="cat in categories"
        :key="cat.key"
        class="category-tab"
        :class="{ active: activeCategory === cat.key }"
        :style="{ '--cat-color': cat.color }"
        @click="activeCategory = cat.key"
      >
        <el-icon size="15"><component :is="cat.icon" /></el-icon>
        <span>{{ cat.title }}</span>
      </div>
    </div>

    <!-- 提示词列表 -->
    <div class="prompt-list">
      <template v-for="cat in categories" :key="cat.key">
        <Transition name="fade">
          <div v-if="activeCategory === cat.key" class="prompt-group">
            <div
              v-for="(prompt, idx) in cat.prompts"
              :key="idx"
              class="prompt-item"
              @click="onSelectPrompt(prompt)"
            >
              <el-icon
                size="14"
                :color="cat.color"
                class="prompt-dot"
              >
                <ChatDotSquare />
              </el-icon>
              <span class="prompt-text">{{ prompt }}</span>
            </div>
          </div>
        </Transition>
      </template>
    </div>

    <!-- 底部提示 -->
    <div class="panel-footer">
      <el-icon size="13"><InfoFilled /></el-icon>
      <span>以上提示基于公司知识库内容，您也可以直接输入任何问题</span>
    </div>
  </div>
</template>

<style scoped lang="scss">
.prompt-panel {
  padding: 20px;
  max-width: 720px;
  margin: 0 auto;
}

.panel-header {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #606266;
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid #ebeef5;
}

/* 分类标签 */
.category-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.category-tab {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 6px 14px;
  border-radius: 20px;
  font-size: 13px;
  cursor: pointer;
  color: #606266;
  background: #f5f7fa;
  border: 1px solid transparent;
  transition: all 0.25s;

  &:hover {
    background: #ecf5ff;
    color: var(--cat-color);
  }

  &.active {
    background: var(--cat-color);
    color: #fff;
    border-color: var(--cat-color);
  }
}

/* 提示词列表 */
.prompt-list {
  min-height: 160px;
}

.prompt-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.prompt-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;

  &:hover {
    background: #f0f5ff;
    border-color: #d9ecff;
    .prompt-text {
      color: #409eff;
    }
  }

  &:active {
    transform: scale(0.995);
  }
}

.prompt-dot {
  flex-shrink: 0;
}

.prompt-text {
  font-size: 13.5px;
  color: #303133;
  line-height: 1.6;
  transition: color 0.2s;
}

/* 底部提示 */
.panel-footer {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 20px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
  font-size: 12px;
  color: #909399;
}

/* 过渡动画 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
