# 后端 Dockerfile 引用说明
# 实际构建文件位于 backend/Dockerfile
# docker-compose.yml 中已配置 build.context: ./backend
# 此文件仅为 deploy/ 目录结构完整性保留

# 如需自定义部署镜像，可在此文件覆写构建逻辑
# FROM python:3.11-slim
# ... 见 backend/Dockerfile
