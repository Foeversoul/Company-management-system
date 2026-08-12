<script setup lang="ts">
import { ref, reactive } from 'vue'
import { User, Lock, ChatDotRound, DataAnalysis, DataBoard } from '@element-plus/icons-vue'
import { useAuth } from '@/composables/useAuth'

const { login } = useAuth()

const formRef = ref()
const loading = ref(false)
const form = reactive({ username: '', password: '' })

async function handleLogin() {
  // 去除用户名首尾空格，防止复制粘贴带入空白导致认证失败
  const username = form.username.trim()
  const password = form.password
  if (!username || !password) return
  loading.value = true
  try { await login(username, password) }
  catch { /* 错误已在 request 拦截器中处理 */ }
  finally { loading.value = false }
}
</script>

<template>
  <div class="login-page">
    <!-- 左侧品牌区 -->
    <div class="login-brand">
      <div class="brand-content">
        <div class="brand-logo">
          <div class="logo-icon">
            <el-icon size="36"><DataBoard /></el-icon>
          </div>
          <h1 class="brand-title">智慧管理平台</h1>
        </div>
        <p class="brand-desc">
          基于 DeepSeek 大模型与 RAG 知识库<br />
          为企业提供智能化的权限管理与数据查询服务
        </p>
        <div class="brand-features">
          <div class="feature-item">
            <el-icon size="18"><ChatDotRound /></el-icon>
            <span>AI 智能对话</span>
          </div>
          <div class="feature-item">
            <el-icon size="18"><Lock /></el-icon>
            <span>RBAC 权限管控</span>
          </div>
          <div class="feature-item">
            <el-icon size="18"><DataAnalysis /></el-icon>
            <span>数据分析查询</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧登录区 -->
    <div class="login-form-area">
      <div class="form-card">
        <div class="form-header">
          <h2>欢迎回来</h2>
          <p>请输入您的账号信息登录系统</p>
        </div>

        <el-form
          ref="formRef"
          :model="form"
          label-position="top"
          class="login-form"
          @keyup.enter="handleLogin"
        >
          <el-form-item prop="username" label="用户名">
            <el-input
              v-model="form.username"
              placeholder="请输入用户名"
              size="large"
            >
              <template #prefix>
                <el-icon><User /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item prop="password" label="密码">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              size="large"
              show-password
            >
              <template #prefix>
                <el-icon><Lock /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item>
            <el-button
              type="primary"
              size="large"
              :loading="loading"
              class="login-btn"
              @click="handleLogin"
            >
              登 录
            </el-button>
          </el-form-item>
        </el-form>

        <!-- 测试账号 -->
        <div class="test-hint">
          <p class="test-title">测试账号</p>
          <div class="test-accounts">
            <span class="test-tag">boss / 123456</span>
            <span class="test-tag">finance / 123456</span>
            <span class="test-tag">employee / 123456</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.login-page {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

// ═══ 左侧品牌区 ═══
.login-brand {
  flex: 0 0 45%;
  background: linear-gradient(135deg, #1e293b 0%, #0f172a 60%, #1a1a2e 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;

  &::before {
    content: '';
    position: absolute;
    top: -30%;
    right: -20%;
    width: 500px;
    height: 500px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(99, 102, 241, 0.15), transparent);
  }

  &::after {
    content: '';
    position: absolute;
    bottom: -20%;
    left: -10%;
    width: 400px;
    height: 400px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(79, 110, 247, 0.1), transparent);
  }
}

.brand-content {
  position: relative;
  z-index: 1;
  text-align: center;
  padding: 40px;
  max-width: 440px;
}

.brand-logo {
  margin-bottom: 20px;
}

.logo-icon {
  width: 64px;
  height: 64px;
  margin: 0 auto 16px;
  background: linear-gradient(135deg, #6366f1, #4f6ef7);
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  box-shadow: 0 8px 32px rgba(79, 110, 247, 0.3);
}

.brand-title {
  font-size: 28px;
  font-weight: 700;
  color: #f1f5f9;
  letter-spacing: 1px;
}

.brand-desc {
  font-size: 15px;
  color: #94a3b8;
  line-height: 1.8;
  margin-bottom: 40px;
}

.brand-features {
  display: flex;
  flex-direction: column;
  gap: 16px;
  align-items: flex-start;
  max-width: 280px;
  margin: 0 auto;
}

.feature-item {
  display: flex;
  align-items: center;
  gap: 12px;
  color: #94a3b8;
  font-size: 14px;
  padding: 10px 16px;
  background: rgba(255, 255, 255, 0.04);
  border-radius: 8px;
  width: 100%;
  transition: all 0.2s ease;

  .el-icon { color: #6366f1; flex-shrink: 0; }
}

// ═══ 右侧登录区 ═══
.login-form-area {
  flex: 0 0 55%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f8fafc;
}

.form-card {
  width: 380px;
  padding: 40px 36px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.06);
}

.form-header {
  text-align: center;
  margin-bottom: 32px;

  h2 {
    font-size: 24px;
    font-weight: 700;
    color: #1e293b;
    margin: 0 0 8px;
  }

  p {
    font-size: 14px;
    color: #64748b;
    margin: 0;
  }
}

.login-form {
  :deep(.el-form-item__label) {
    font-weight: 500;
    color: #475569;
    padding-bottom: 6px;
  }

  :deep(.el-input__wrapper) {
    border-radius: 8px;
    box-shadow: 0 0 0 1px #e2e8f0 inset;
    transition: box-shadow 0.2s ease;

    &:hover { box-shadow: 0 0 0 1px #cbd5e1 inset; }
    &.is-focus { box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.2) inset; }
  }
}

.login-btn {
  width: 100%;
  height: 44px;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 2px;
  border-radius: 8px;
  margin-top: 4px;
}

.test-hint {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid #f1f5f9;
}

.test-title {
  font-size: 13px;
  color: #94a3b8;
  margin: 0 0 10px;
  text-align: center;
}

.test-accounts {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: center;
}

.test-tag {
  font-size: 12px;
  color: #64748b;
  padding: 4px 12px;
  background: #f1f5f9;
  border-radius: 4px;
  font-family: 'JetBrains Mono', 'Consolas', monospace;
}
</style>
