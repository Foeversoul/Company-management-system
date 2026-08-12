<script setup lang="ts">
// 加载态骨架屏
</script>

<template>
  <div class="skeleton-loader">
    <el-skeleton :rows="3" animated />
  </div>
</template>

<style scoped lang="scss">
.skeleton-loader {
  padding: 12px;
  background: #f5f7fa;
  border-radius: 8px;
  margin-bottom: 20px;
  max-width: 70%;
}
</style>
