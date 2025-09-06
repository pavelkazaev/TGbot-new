from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.redis import RedisJobStore

scheduler = AsyncIOScheduler(
    jobstores={
        "default": RedisJobStore(
            host="localhost",
            port=6379,
            db=9,                       # выделите отдельную БД под задачи
            jobs_key="tg_jobs",
            run_times_key="tg_runs"
        )
    },
    timezone="Europe/Moscow"
)
