"""Celery 应用实例

Broker 与 Backend 均指向 Redis，用于异步处理耗时任务
（对话摘要生成、长文本生成、批量数据处理）。
"""
from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "company_auth",
    broker=settings.redis_url,
    backend=settings.redis_url,
    # 显式声明任务模块，确保 worker 启动时自动注册自定义任务
    include=["app.tasks.chat_tasks", "app.tasks.summary_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 单任务最长 5 分钟
    worker_prefetch_multiplier=1,
)
