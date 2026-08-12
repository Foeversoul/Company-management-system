# 公司权限管理系统 - Makefile 快捷命令
# Windows 环境需安装 make（或使用 scripts/windows/*.ps1 脚本）

.PHONY: help dev build up down logs ps clean migrate seed test lint

# 默认目标
help:
	@echo "公司权限管理系统 - 可用命令："
	@echo "  make dev       启动开发模式（后端+前端本地运行）"
	@echo "  make build     构建所有 Docker 镜像"
	@echo "  make up        启动全部 Docker 服务（后台）"
	@echo "  make down      停止全部 Docker 服务"
	@echo "  make logs      查看所有服务日志"
	@echo "  make ps        查看服务状态"
	@echo "  make migrate   执行数据库迁移"
	@echo "  make seed      初始化种子数据"
	@echo "  make test      运行测试"
	@echo "  make lint      代码检查（ruff + mypy + vue-tsc）"
	@echo "  make clean     清理构建产物与容器"

# ===== 开发模式 =====
dev:
	@echo "启动开发模式..."
	@echo "后端：http://localhost:8000/docs"
	@echo "前端：http://localhost:5173"
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
	cd frontend && npm run dev

# ===== Docker 操作 =====
build:
	docker-compose build

up:
	docker-compose up -d

down:
	docker-compose down

logs:
	docker-compose logs -f --tail=100

ps:
	docker-compose ps

# ===== 数据库 =====
migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python scripts/seed_data.py

# ===== 测试与检查 =====
test:
	cd backend && pytest -v
	cd frontend && npm run test || true

lint:
	cd backend && ruff check . && mypy app
	cd frontend && npx vue-tsc --noEmit

clean:
	docker-compose down -v
	rm -rf backend/.venv frontend/node_modules backend/.pytest_cache backend/.ruff_cache
	@echo "清理完成"
