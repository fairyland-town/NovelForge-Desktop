"""Celery 异步任务队列实例。"""

from celery import Celery

celery_app = Celery(
    "universal_novel_ai",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0",
    include=[],  # 在此注册任务模块，如 "tasks.generation"
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
