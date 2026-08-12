"""FastAPI 应用入口

职责：
1. 创建 FastAPI 应用实例
2. 注册中间件（顺序：异常捕获 → 请求ID → 认证 → RBAC → 限流 → 审计）
3. 注册全局异常处理器
4. 挂载 v1 路由
5. 配置 CORS
6. 管理生命周期（启动时初始化日志、连接池；关闭时释放资源）
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.response import UTF8JSONResponse
from app.middlewares.audit_middleware import AuditMiddleware
from app.middlewares.auth_middleware import AuthMiddleware
from app.middlewares.error_handler import register_exception_handlers
from app.middlewares.metrics_middleware import MetricsMiddleware
from app.middlewares.rate_limit_middleware import RateLimitMiddleware
from app.middlewares.rbac_middleware import RBACMiddleware
from app.middlewares.request_id_middleware import RequestIDMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # ===== 启动 =====
    # 日志：初始化分级文件存储，并启动异步落库（WARNING+ 写入 MySQL 供查询分析）
    from app.services.log_service import log_writer
    from app.core.logging import setup_logging

    setup_logging(db_sink=log_writer.sink)
    await log_writer.start()
    logger.info("=== {} v{} 启动中 ===", settings.APP_NAME, settings.APP_VERSION)
    logger.info("数据库: {}:{}", settings.MYSQL_HOST, settings.MYSQL_PORT)
    logger.info("Redis: {}:{}", settings.REDIS_HOST, settings.REDIS_PORT)

    # 幂等初始化 AI 服务相关表（CREATE TABLE IF NOT EXISTS，兼容已初始化数据库）
    from app.services.ai_service import init_tables
    await init_tables()

    yield

    # ===== 关闭 =====
    logger.info("=== 应用关闭，释放资源 ===")
    # 停止异步日志写入器并 flush 剩余日志
    await log_writer.stop()
    from app.core.redis_client import close_redis
    from app.core.database import engine
    await close_redis()
    # 释放 SQLAlchemy 异步引擎连接池（最多 30 连接），避免热重载/容器重启时连接泄漏
    await engine.dispose()


def create_app() -> FastAPI:
    """应用工厂：创建并配置 FastAPI 实例"""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="基于 RAG 与 DeepSeek 的公司权限管理系统 API",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
        default_response_class=UTF8JSONResponse,
    )

    # ===== 中间件（注册顺序与执行顺序相反，最后注册的最先执行）=====
    app.add_middleware(AuditMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RBACMiddleware)
    app.add_middleware(AuthMiddleware)
    app.add_middleware(RequestIDMiddleware)

    # CORS 跨域
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 指标采集：最后注册使其位于最外层，覆盖全部请求（含被拒绝的 401/403）
    app.add_middleware(MetricsMiddleware)

    # 全局异常处理
    register_exception_handlers(app)

    # 挂载路由
    app.include_router(api_router)

    return app


# 创建应用实例（uvicorn app.main:app 引用）
app = create_app()
