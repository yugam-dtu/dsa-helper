import asyncio
import logging
import time
from datetime import UTC, datetime

from sqlalchemy import select

from database import Session, User
from leetcode import SyncError
from practice import sync

logger = logging.getLogger(__name__)


def tick():
    with Session() as db:
        ids = db.scalars(
            select(User.id)
            .where(User.next_sync <= datetime.now(UTC))
            .order_by(User.next_sync)
            .limit(50)
        ).all()
    for user_id in ids:
        try:
            with Session() as db:
                sync(db, user_id, automatic=True)
        except SyncError as exc:
            logger.warning("Sync for user %s: %s", user_id, exc)
        except Exception:
            logger.exception("Sync failed for user %s", user_id)


async def periodic():
    """Catch up on startup, then check while this web service is awake."""
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            logger.exception("Embedded scheduler unavailable")
        await asyncio.sleep(900)


if __name__ == "__main__":
    while True:
        try:
            tick()
        except Exception:
            logger.exception("Scheduler unavailable")
        time.sleep(60)
