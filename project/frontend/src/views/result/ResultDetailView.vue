<script setup lang="ts">
import { useRouter } from 'vue-router'
const router = useRouter()
</script>

<template>
  <div class="result-detail">
    <el-page-header @back="router.back()">
      <template #content>查询结果详情</template>
    </el-page-header>
    <el-card class="content-card">
      <el-empty description="结果详情内容（待实现）" />
    </el-card>
  </div>
</template>

<style scoped lang="scss">
.result-detail { padding: 16px; }
.content-card { margin-top: 16px; }
</style>
