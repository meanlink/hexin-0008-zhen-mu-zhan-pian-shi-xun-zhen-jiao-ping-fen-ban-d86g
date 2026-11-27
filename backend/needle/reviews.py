import json
from uuid import uuid4

from infra.queue import PENDING, redis
from infra.roles import JobState

TTL = 24 * 60 * 60


def ensure_job(db, job_id, felt_code):
    """Jobs are normally recorded at enqueue time; this is the worker-side fallback."""
    if not job_id or not felt_code:
        return
    if db.one("SELECT job_id FROM boundary_jobs WHERE job_id=%s", (job_id,)):
        return
    strip = db.one("SELECT pattern FROM felts WHERE code=%s", (felt_code,))
    if strip:
        db.execute("""INSERT INTO boundary_jobs(job_id, felt_code, pattern, state)
                      VALUES (%s,%s,%s,'queued')""", (job_id, felt_code, strip["pattern"]))


def start(db, job_id):
    row = db.one("SELECT attempts FROM boundary_jobs WHERE job_id=%s FOR UPDATE", (job_id,))
    attempts = (int(row["attempts"]) if row else 0) + 1
    db.execute("""UPDATE boundary_jobs SET state='running', attempts=%s,
                  updated_at=CURRENT_TIMESTAMP WHERE job_id=%s""", (attempts, job_id))
    return attempts


def attempts(db, job_id):
    row = db.one("SELECT attempts FROM boundary_jobs WHERE job_id=%s", (job_id,))
    return int(row["attempts"]) if row else 0


def finish(db, job_id, state, reason=None):
    if not job_id:
        return
    db.execute("""UPDATE boundary_jobs SET state=%s, reason=%s,
                  updated_at=CURRENT_TIMESTAMP WHERE job_id=%s""", (state, reason, job_id))


def retry(db, job_id, reason="基准刚刚变动，重新计算"):
    finish(db, job_id, "queued", reason)


def park_or_retry(db, job_id, felt_code, pattern, reason):
    """Settle a request whose reference set is currently too small.

    Takes the pattern generation lock and re-checks, so a replenishment that
    commits concurrently can never be missed: if the set has become sufficient
    the request is requeued (return True) instead of being parked (return False).
    The original job id is kept either way."""
    from needle.ledger import pattern_revision, reference_rows
    from needle.reference import boundary_problem

    if not job_id:
        return False
    ensure_job(db, job_id, felt_code)
    pattern_revision(db, pattern, lock=True)
    if boundary_problem(reference_rows(db, pattern)):
        finish(db, job_id, "waiting", reason)
        return False
    finish(db, job_id, "queued", "基准已补足，自动恢复计算")
    return True


def commit_run(db, job_id, felt_code, pattern, revision, reference_codes, count, result):
    """Publish a run only if the pattern's reference generation is unchanged.
    Returns None when a retirement landed while the model was being fitted, so
    the caller can redo the calculation instead of showing a stale score.

    The done status is written to Redis while still holding the generation lock:
    a retirement that follows will acquire the same lock and overwrite it with
    `waiting`, so a late old score can never be shown after a retirement."""
    from needle.ledger import pattern_revision

    if pattern_revision(db, pattern, lock=True) != revision:
        return None
    if not db.one("SELECT job_id FROM boundary_jobs WHERE job_id=%s FOR UPDATE", (job_id,)):
        return None
    run_id = uuid4().hex
    db.execute("""INSERT INTO boundary_runs(id, job_id, felt_code, pattern, revision,
                  reference_count, state, result) VALUES (%s,%s,%s,%s,%s,%s,'valid',%s)""",
               (run_id, job_id, felt_code, pattern, revision, count,
                json.dumps(result, ensure_ascii=False, allow_nan=False)))
    for code in reference_codes:
        db.execute("INSERT INTO boundary_run_references(run_id, felt_code) VALUES (%s,%s)",
                   (run_id, code))
    finish(db, job_id, "done")
    cache(job_id, JobState.DONE.value, result=result)
    return run_id


def _invalidate_runs(db, pattern, felt_code, reason):
    runs = db.all("""SELECT DISTINCT r.id, r.job_id FROM boundary_runs r
                     JOIN boundary_run_references rr ON rr.run_id=r.id
                     WHERE r.pattern=%s AND r.state='valid' AND rr.felt_code=%s""",
                  (pattern, felt_code))
    for run in runs:
        db.execute("""UPDATE boundary_runs SET state='invalidated', reason=%s,
                      invalidated_at=CURRENT_TIMESTAMP WHERE id=%s""", (reason, run["id"]))
    return runs


def _invalidate_slips(db, pattern, felt_code):
    rows = db.all("""SELECT DISTINCT p.felt_code, p.ordinal FROM practice_slips p
                     JOIN slip_references sr ON sr.felt_code=p.felt_code AND sr.ordinal=p.ordinal
                     JOIN felts f ON f.code=p.felt_code
                     WHERE f.pattern=%s AND p.invalidated_at IS NULL AND sr.felt_ref=%s""",
                  (pattern, felt_code))
    for row in rows:
        db.execute("""UPDATE practice_slips SET invalidated_at=CURRENT_TIMESTAMP
                      WHERE felt_code=%s AND ordinal=%s""", (row["felt_code"], row["ordinal"]))
    return rows


def retire(db, pattern, felt_code, reason):
    """Invalidate every score fitted against `felt_code`.

    Completed reviews move to `invalidated` so their stale scores can never be
    shown again. Reviews that are still computing (or queued behind the worker)
    are left alone: their own commit is refused by the revision guard and they
    re-fit or park themselves against the remaining references.

    Must run in the same transaction as the revision bump, i.e. while holding
    the pattern_state row lock."""
    runs = _invalidate_runs(db, pattern, felt_code, reason)
    _invalidate_slips(db, pattern, felt_code)
    job_ids = []
    for run in runs:
        job_id = run["job_id"]
        if not job_id or job_id in job_ids:
            continue
        job_ids.append(job_id)
    if job_ids:
        for job_id in job_ids:
            db.execute("""UPDATE boundary_jobs SET state='invalidated', reason=%s,
                          updated_at=CURRENT_TIMESTAMP
                          WHERE job_id=%s AND state='done'""", (reason, job_id))
    return job_ids


def publish_invalidated(job_ids, reason="所用基准毡已停用，该次回看分数失效"):
    for job_id in job_ids:
        cache(job_id, JobState.INVALIDATED.value, reason=reason)


def cache(job_id, status, result=None, reason=None):
    row = {"id": job_id, "status": status}
    if result is not None:
        row["result"] = result
    if reason is not None:
        row["error"] = reason
    redis.set(f"job:{job_id}", json.dumps(row, ensure_ascii=False, allow_nan=False), ex=TTL)


def requeue(job_id, felt_code):
    message = {"id": job_id, "kind": "boundary", "payload": {"felt": felt_code}}
    redis.lpush(PENDING, json.dumps(message, ensure_ascii=False))
    cache(job_id, JobState.QUEUED.value)


def waiting_jobs(db, pattern):
    return db.all("""SELECT job_id, felt_code FROM boundary_jobs
                     WHERE pattern=%s AND state='waiting' ORDER BY created_at""", (pattern,))


def resume(db, pattern):
    """Replay requests suspended by a retirement once this pattern's reference
    set can be fitted again. Returns them for re-enqueueing."""
    from needle.ledger import reference_rows
    from needle.reference import boundary_problem

    if boundary_problem(reference_rows(db, pattern)):
        return []
    jobs = waiting_jobs(db, pattern)
    for job in jobs:
        finish(db, job["job_id"], "queued", "基准已补足，自动恢复计算")
    return jobs
