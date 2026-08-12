"""应用配置模块

使用 pydantic-settings 从环境变量加载配置，提供单例 settings 对象。
所有敏感信息（密码、密钥）通过 .env 文件注入，不硬编码。
"""
from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置类，字段与 .env 文件中的变量名一一对应"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ===== 应用基本信息 =====
    APP_NAME: str = "公司权限管理系统"
    APP_VERSION: str = "0.1.0"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    BACKEND_DEBUG: bool = True
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost"

    # ===== MySQL 数据库配置 =====
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "company_app"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "company_auth"

    @property
    def database_url(self) -> str:
        """异步 MySQL 连接串（aiomysql 驱动）"""
        return (
            f"mysql+aiomysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}?charset=utf8mb4"
        )

    @property
    def database_url_sync(self) -> str:
        """同步 MySQL 连接串（Alembic 迁移用）"""
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}?charset=utf8mb4"
        )

    # ===== Redis 配置 =====
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""

    @property
    def redis_url(self) -> str:
        pwd = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{pwd}{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    # ===== JWT 配置 =====
    JWT_SECRET_KEY: str = "change_me_in_production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # ===== 云端大模型（DeepSeek-V3）配置 =====
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    CLOUD_LLM_TIMEOUT: int = 10
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 3
    CIRCUIT_BREAKER_RECOVERY_TIMEOUT: int = 300

    # ===== Dify RAG 配置 =====
    DIFY_BASE_URL: str = "http://dify:3000/v1"
    DIFY_API_KEY: str = ""
    DIFY_WORKFLOW_TIMEOUT: int = 10

    # ===== ChromaDB 配置 =====
    CHROMA_HOST: str = "localhost"
    CHROMA_PORT: int = 8001
    CHROMA_COLLECTION_NAME: str = "company_kb"
    EMBEDDING_MODEL: str = "BAAI/bge-small-zh"

    # ===== 限流配置（分级限流：按接口类型使用独立计数器，避免互相挤占） =====
    RATE_LIMIT_PER_MINUTE: int = 10          # 写操作默认（用户/公告/切换等管理动作）
    RATE_LIMIT_WINDOW: int = 60              # 限流窗口（秒）
    RATE_LIMIT_READ_PER_MINUTE: int = 60     # 读接口（查询列表/详情/状态）
    RATE_LIMIT_CHAT_PER_MINUTE: int = 30     # AI 对话（send/stream，SSE 流式仅计一次）

    # ===== 对话记忆配置 =====
    MEMORY_SESSION_TTL: int = 86400
    MEMORY_WINDOW_ROUNDS: int = 5
    MEMORY_SUMMARY_INTERVAL: int = 3

    # ===== 日志配置 =====
    LOG_LEVEL: str = "INFO"                       # 控制台/普通文件最低级别
    LOG_DIR: str = "logs"                          # 日志文件目录
    LOG_DB_LEVEL: str = "WARNING"                  # 落库（MySQL 可查询）的最低级别，默认 WARNING+
    LOG_DB_RETENTION_DAYS: int = 180               # DB 日志保留天数，超期自动清理
    LOG_WARNING_RETENTION_DAYS: int = 60           # WARNING 日志文件保留天数
    LOG_ERROR_RETENTION_DAYS: int = 90             # ERROR/CRITICAL 日志文件保留天数

    @property
    def cors_origins_list(self) -> List[str]:
        """CORS 允许来源列表"""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """获取配置单例，避免重复读取 .env 文件"""
    return Settings()


# 全局配置单例
settings = get_settings()
