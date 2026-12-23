"""调度器适配：代替 gsuid_core 的 ``apscheduler`` 全局实例。

旧代码里只用到「按 时:分 每天触发一次的 cron job」：``add_job`` /
``reschedule_job`` / ``remove_job`` / ``@scheduled_job``。这里用单个 asyncio
后台循环实现，跟随事件循环启停，不引入额外依赖。
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .logger import logger


@dataclass
class _CronJob:
    job_id: str
    func: Callable[..., Any]
    hour: int
    minute: int
    name: str = ""


class MiniScheduler:
    def __init__(self) -> None:
        self._jobs: dict[str, _CronJob] = {}
        self._fired: dict[str, tuple[int, int, int, int, int]] = {}
        self._task: asyncio.Task[None] | None = None
        self._running_jobs: set[asyncio.Task[None]] = set()
        self._stopped = True

    # ── 作业注册（对齐 apscheduler 用法） ──

    def add_job(self, func: Callable[..., Any], trigger: str = "cron", **kwargs: Any) -> None:
        job_id = str(
            kwargs.get("id") or f"{getattr(func, '__module__', '')}.{getattr(func, '__name__', 'job')}"
        )
        if job_id in self._jobs and not kwargs.get("replace_existing", True):
            return
        self._jobs[job_id] = _CronJob(
            job_id=job_id,
            func=func,
            hour=int(kwargs.get("hour", 0)),
            minute=int(kwargs.get("minute", 0)),
            name=str(kwargs.get("name") or ""),
        )
        self._fired.pop(job_id, None)

    def scheduled_job(
        self, trigger: str = "cron", **kwargs: Any
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            self.add_job(func, trigger, **kwargs)
            return func

        return decorator

    def reschedule_job(self, job_id: str, **kwargs: Any) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            return
        job.hour = int(kwargs.get("hour", job.hour))
        job.minute = int(kwargs.get("minute", job.minute))
        self._fired.pop(job_id, None)

    def remove_job(self, job_id: str) -> None:
        self._jobs.pop(job_id, None)
        self._fired.pop(job_id, None)

    def get_job(self, job_id: str) -> _CronJob | None:
        return self._jobs.get(job_id)

    # ── 生命周期 ──

    def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stopped = False
        self._task = asyncio.create_task(self._loop())

    async def shutdown(self) -> None:
        self._stopped = True
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def _loop(self) -> None:
        while not self._stopped:
            try:
                self._tick(datetime.now())
            except Exception as exc:  # pragma: no cover - defensive loop guard
                logger.warning(f"[CloudGameUID] 定时任务调度异常: {exc}")
            await asyncio.sleep(15)

    def _tick(self, now: datetime) -> None:
        day_key = (now.year, now.month, now.day, now.hour, now.minute)
        for job in list(self._jobs.values()):
            if (now.hour, now.minute) != (job.hour, job.minute):
                continue
            if self._fired.get(job.job_id) == day_key:
                continue
            self._fired[job.job_id] = day_key
            task = asyncio.create_task(self._run_job(job))
            self._running_jobs.add(task)
            task.add_done_callback(self._running_jobs.discard)

    @staticmethod
    async def _run_job(job: _CronJob) -> None:
        try:
            result = job.func()
            if asyncio.iscoroutine(result):
                await result
        except Exception as exc:
            logger.exception(f"[CloudGameUID] 定时任务 {job.job_id} 执行异常: {exc}")


scheduler = MiniScheduler()

__all__ = ["MiniScheduler", "scheduler"]
