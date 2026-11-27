import json
import logging
from pathlib import Path

from fastapi import HTTPException

import domain
from infra.db import tx
from infra.queue import PENDING, PROCESSING, redis
from infra.roles import JobState
from needle import reviews

HEARTBEAT = Path("/tmp/hexin-heartbeat")
logger = logging.getLogger(__name__)


def read_state(job_id):
    with tx() as db:
        return db.one("SELECT state, reason FROM boundary_jobs WHERE job_id=%s", (job_id,))


def run():
    handlers = getattr(domain, "JOBS", {})
    # One worker per standalone stack. Recover interrupted read-only calculations.
    while redis.rpoplpush(PROCESSING, PENDING):
        continue
    while True:
        HEARTBEAT.touch()
        item = redis.brpoplpush(PENDING, PROCESSING, timeout=2)
        if item is None:
            continue
        job = json.loads(item)
        job_id = job["id"]
        try:
            with tx() as db:
                reviews.ensure_job(db, job_id, job["payload"].get("felt"))
                reviews.start(db, job_id)
            reviews.cache(job_id, JobState.RUNNING.value)
            result = handlers[job["kind"]](job["payload"], job_id)
            if result is not None:
                # The handler published the result and its `done` status itself
                # while holding the pattern generation lock, so a retirement can
                # never be overwritten by a late stale completion here.
                pass
            else:
                # The handler parked the job (waiting for references), asked for a
                # retry, or failed; reconcile the cached status with the database.
                row = read_state(job_id) or {}
                if row.get("state") == "waiting":
                    reviews.cache(job_id, JobState.WAITING.value, reason=row.get("reason"))
                elif row.get("state") == "failed":
                    reviews.cache(job_id, JobState.FAILED.value, reason=row.get("reason"))
                elif row.get("state") == "queued":
                    reviews.cache(job_id, JobState.QUEUED.value, reason=row.get("reason"))
        except HTTPException as error:
            with tx() as db:
                reviews.finish(db, job_id, "failed", str(error.detail))
            reviews.cache(job_id, JobState.FAILED.value, reason=str(error.detail))
        except Exception:
            logger.exception("Calculation failed for %s", job_id)
            with tx() as db:
                reviews.finish(db, job_id, "failed", "模型计算失败，请核对输入后重试")
            reviews.cache(job_id, JobState.FAILED.value, reason="模型计算失败，请核对输入后重试")
        redis.lrem(PROCESSING, 1, item)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
