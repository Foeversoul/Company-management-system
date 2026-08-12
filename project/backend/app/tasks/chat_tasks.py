"""对话相关异步任务"""
from app.tasks.celery_app import celery_app


@celery_app.task(name="chat.process_message")
def process_message_task(session_id: str, message: str, user_id: int):
    """异步处理对话消息（耗时场景）"""
    # TODO: 实现异步对话处理逻辑
    return {"session_id": session_id, "status": "processed"}
