import logging

from backend.config.settings import settings

logger = logging.getLogger(__name__)

# Graceful Celery initialization: on HF Spaces there is no Redis,
# so we catch connection errors and expose a None sentinel that
# tasks.py can check before dispatching.
try:
    from celery import Celery

    celery_app = Celery(
        "intellireview",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND,
        include=["backend.api.tasks"],
    )

    celery_app.conf.update(
        task_track_started=True,
        task_time_limit=settings.CELERY_TASK_TIME_LIMIT,
        task_soft_time_limit=settings.CELERY_TASK_SOFT_TIME_LIMIT,
        worker_concurrency=settings.CELERY_WORKER_CONCURRENCY,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
    )
    logger.info("Celery app initialised (broker=%s)", settings.CELERY_BROKER_URL)
except Exception as exc:  # noqa: BLE001 - any broker/init failure must fall back to in-process tasks
    celery_app = None  # type: ignore[assignment]
    logger.warning("Celery unavailable (%s). Tasks will run in-process via BackgroundTasks.", exc)
