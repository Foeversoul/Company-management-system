# 前端镜像构建：多阶段构建（node 构建 → nginx 服务）

# ===== 阶段 1：构建 =====
FROM node:18-alpine AS builder
WORKDIR /app

# 安装依赖（利用缓存）
COPY package.json ./
RUN npm install --registry=https://registry.npmmirror.com

# 构建生产版本
COPY . .
RUN npm run build

# ===== 阶段 2：Nginx 服务 =====
FROM nginx:alpine
# 复制构建产物
COPY --from=builder /app/dist /usr/share/nginx/html
# 复制 Nginx 配置
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
    CMD wget -q --spider http://localhost/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
