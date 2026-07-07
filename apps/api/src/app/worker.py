"""Worker entrypoint: APScheduler-driven connector polling (E3).

Same Docker image as the API, different command. The 5-minute calendar poll
is the whole job today; arq consumers for agent runs join in E5. Sync work
runs in a thread so a slow Google response never blocks the event loop or a
future job's schedule.
"""

import asyncio
import logging
from datetime import UTC, datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import get_settings
from app.modules.ingest.sync import sync_all_accounts

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
logger = logging.getLogger("worker")

HEARTBEAT_SECONDS = 300
SYNC_INTERVAL_MINUTES = 5


async def _calendar_poll() -> None:
    try:
        synced = await asyncio.to_thread(sync_all_accounts)
        if synced:
            logger.info("calendar poll: synced %d account(s)", synced)
    except Exception:
        logger.exception("calendar poll crashed; next run in %d min", SYNC_INTERVAL_MINUTES)


async def run() -> None:
    settings = get_settings()
    logger.info(
        "worker started (env=%s, google_configured=%s)",
        settings.env,
        settings.google_configured,
    )
    scheduler = AsyncIOScheduler(timezone=UTC)
    scheduler.add_job(
        _calendar_poll,
        "interval",
        minutes=SYNC_INTERVAL_MINUTES,
        next_run_time=datetime.now(tz=UTC),  # first poll immediately
        coalesce=True,
        max_instances=1,  # a slow sync must not overlap the next tick
    )
    scheduler.start()
    while True:
        logger.info("heartbeat")
        await asyncio.sleep(HEARTBEAT_SECONDS)


if __name__ == "__main__":
    asyncio.run(run())
