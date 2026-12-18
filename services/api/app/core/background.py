import asyncio
import contextlib
from collections.abc import AsyncIterator, Sequence
from typing import Protocol

import structlog


class BackgroundJob(Protocol):
    name: str
    interval_seconds: float

    async def run(self) -> None: ...


async def _run_job(job: BackgroundJob) -> None:
    logger = structlog.get_logger("background")
    while True:
        await asyncio.sleep(job.interval_seconds)
        try:
            await job.run()
        except Exception:
            logger.exception("background_job_failed", job=job.name)


@contextlib.asynccontextmanager
async def run_background_jobs(jobs: Sequence[BackgroundJob]) -> AsyncIterator[None]:
    tasks = [asyncio.create_task(_run_job(job)) for job in jobs]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
