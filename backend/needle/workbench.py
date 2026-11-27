from fastapi import APIRouter, Depends, HTTPException

from infra.auth import access
from infra.db import tx
from infra.queue import enqueue
from needle.ledger import FELT_FIELDS, STITCH_FIELDS, felt, put, samples, stitch
from needle.measurements import FeltInput, StitchInput

router = APIRouter(prefix="/felts")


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
            if body.label != "normal":
                raise HTTPException(409, "基准毡只接收已确认正常的标注")
        elif body.label == "normal":
            raise HTTPException(409, "练习针脚不能直接写入基准组")
        if db.one("SELECT ordinal FROM stitches WHERE felt_code=%s AND ordinal=%s", (code, body.ordinal)):
            raise HTTPException(409, "该毡已经登记此针号")
        put(db, "stitches", STITCH_FIELDS, {**body.model_dump(), "felt_code": code, "annotated_by": user["email"]})
        return stitch(db, code, body.ordinal)


@router.post("/{code}/boundary", status_code=202)
def queue_boundary(code: str, user=Depends(access("operator", "admin"))):
    with tx() as db:
        if felt(db, code)["cohort"] != "exercise":
            raise HTTPException(409, "只对练习毡进行针脚回看")
    return {"job_id": enqueue("boundary", {"felt": code})}
