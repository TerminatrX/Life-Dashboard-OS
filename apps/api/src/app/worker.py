"""Worker entrypoint.

E0 placeholder: logs a heartbeat so the compose service is observable.
E3 replaces the loop body with APScheduler-driven connector syncs and
arq job consumption.
"""

import asyncio
import logging

from app.core.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
logger = logging.getLogger("worker")

HEARTBEAT_SECONDS = 30


async def run() -> None:
    settings = get_settings()
    logger.info("worker started (env=%s)", settings.env)
    while True:
        logger.info("heartbeat")
        await asyncio.sleep(HEARTBEAT_SECONDS)


if __name__ == "__main__":
    asyncio.run(run())
