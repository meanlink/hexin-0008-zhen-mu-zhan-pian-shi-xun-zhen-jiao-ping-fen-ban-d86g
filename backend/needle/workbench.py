from fastapi import APIRouter, Depends, HTTPException

from infra.auth import access
from infra.db import tx
from infra.queue import enqueue
from needle import reviews
from needle.reference import boundary_problem
from needle.ledger import (FELT_FIELDS, STITCH_FIELDS, bump_revision, felt, pattern_revision,
                           put, reference_felts, reference_rows, samples, stitch)
from needle.measurements import FeltInput, StitchInput

router = APIRouter(prefix="/felts")


def fit_or_resume(db, pattern):
    """After the reference set grows, replay requests that were waiting for it."""
    if boundary_problem(reference_rows(db, pattern)):
        return []
    return reviews.resume(db, pattern)


def reenqueue(jobs):
    for job in jobs:
        reviews.requeue(job["job_id"], job["felt_code"])


@router.get("")
def list_felts(user=Depends(access())):
    with tx() as db:
        return db.all("""SELECT f.*, (SELECT COUNT(*) FROM stitches s WHERE s.felt_code=f.code) AS needle_count
                         FROM felts f ORDER BY f.cohort,f.code""")


@router.post("", status_code=201)
def create_felt(body: FeltInput, user=Depends(access("operator", "admin"))):
    if body.cohort == "reference" and user["role"] != "admin":
        raise HTTPException(403, "只有教师可登记基准毡")
    with tx() as db:
        if db.one("SELECT code FROM felts WHERE code=%s", (body.code,)):
            raise HTTPException(409, "毡片号已登记")
        put(db, "felts", FELT_FIELDS, body.model_dump())
    return body.model_dump()


@router.get("/reference/{pattern}")
def reference_status(pattern: str, user=Depends(access())):
    with tx() as db:
        problem = boundary_problem(reference_rows(db, pattern))
        return {"pattern": pattern, "paused": problem is not None, "reason": problem,
                "usable_needles": len(reference_rows(db, pattern)),
                "felts": reference_felts(db, pattern),
                "waiting_jobs": [job["job_id"] for job in reviews.waiting_jobs(db, pattern)]}


@router.post("/{code}/retire")
def retire(code: str, user=Depends(access("admin"))):
    with tx() as db:
        strip = felt(db, code, lock=True)
        if strip["cohort"] != "reference":
            raise HTTPException(409, "只有基准毡可以停用")
        if strip["retired_at"] is not None:
            raise HTTPException(409, "该基准毡已经停用")
        pattern = strip["pattern"]
        # Holding the pattern generation lock orders this retirement against any
        # concurrent calculation: a fit that started on the old generation either
        # committed first (and is now invalidated below) or will see a bumped
        # revision and refuse to publish its stale score.
        pattern_revision(db, pattern, lock=True)
        reason = "基准毡 " + code + " 已停用，相关分数失效"
        db.execute("UPDATE felts SET retired_at=CURRENT_TIMESTAMP, retired_by=%s WHERE code=%s",
                   (user["email"], code))
        bump_revision(db, pattern)
        affected = reviews.retire(db, pattern, code, reason)
        # A review that was still computing when the retirement landed is re-fit
        # against the remaining references under its original job id. If those
        # still fit it restarts at once; otherwise it waits for replenishment.
        resumed = fit_or_resume(db, pattern)
    reviews.publish_invalidated(set(affected) - {job["job_id"] for job in resumed}, reason)
    reenqueue(resumed)
    return {"code": code, "pattern": pattern, "retired": True,
            "affected_jobs": affected,
            "resumed_jobs": [job["job_id"] for job in resumed]}


@router.get("/{code}/stitches")
def list_stitches(code: str, user=Depends(access())):
    with tx() as db:
        strip = felt(db, code)
        return {"felt": strip, "stitches": samples(db, code)}


@router.post("/{code}/stitches", status_code=201)
def annotate(code: str, body: StitchInput, user=Depends(access("operator", "admin"))):
    with tx() as db:
        strip = felt(db, code, lock=True)
        if strip["cohort"] == "reference":
            if user["role"] != "admin":
                raise HTTPException(403, "基准毡的针脚由教师标定")
            if strip["retired_at"] is not None:
                raise HTTPException(409, "该基准毡已停用，不能再补标")
            if body.label != "normal":
                raise HTTPException(409, "基准毡只接收已确认正常的标注")
        elif body.label == "normal":
            raise HTTPException(409, "练习针脚不能直接写入基准组")
        if db.one("SELECT ordinal FROM stitches WHERE felt_code=%s AND ordinal=%s", (code, body.ordinal)):
            raise HTTPException(409, "该毡已经登记此针号")
        put(db, "stitches", STITCH_FIELDS, {**body.model_dump(), "felt_code": code, "annotated_by": user["email"]})
        row = stitch(db, code, body.ordinal)
        resumed = []
        if strip["cohort"] == "reference":
            pattern_revision(db, strip["pattern"], lock=True)
            bump_revision(db, strip["pattern"])
            resumed = fit_or_resume(db, strip["pattern"])
    reenqueue(resumed)
    return {**row, "resumed_jobs": [job["job_id"] for job in resumed]}


@router.post("/{code}/boundary", status_code=202)
def queue_boundary(code: str, user=Depends(access("operator", "admin"))):
    with tx() as db:
        strip = felt(db, code, lock=True)
        if strip["cohort"] != "exercise":
            raise HTTPException(409, "只对练习毡进行针脚回看")
        problem = boundary_problem(reference_rows(db, strip["pattern"]))
        if problem:
            raise HTTPException(409, "该线型回看已暂停：" + problem + "。补足基准后自动恢复。")
        job_id = enqueue("boundary", {"felt": code})
        reviews.ensure_job(db, job_id, code)
    return {"job_id": job_id}
