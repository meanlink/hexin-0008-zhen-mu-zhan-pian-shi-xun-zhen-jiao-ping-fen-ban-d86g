from fastapi import APIRouter, Depends, HTTPException

from infra.auth import access
from infra.db import tx
from needle.boundary import Boundary
from needle.ledger import felt, reference_rows, slip, stitch
from needle.measurements import PracticeInput, VerificationInput

router = APIRouter(prefix="/practice")


@router.get("")
def queue(user=Depends(access())):
    with tx() as db:
        return db.all("""SELECT p.*, f.lesson, f.pattern FROM practice_slips p JOIN felts f ON p.felt_code=f.code
                         ORDER BY p.state,p.felt_code,p.ordinal""")


@router.post("", status_code=201)
def issue(body: PracticeInput, user=Depends(access("admin"))):
    with tx() as db:
        strip = felt(db, body.felt_code)
        row = stitch(db, body.felt_code, body.ordinal, lock=True)
        if strip["cohort"] != "exercise":
            raise HTTPException(409, "只为练习毡开复练签")
        if row["label"] == "transition":
            raise HTTPException(409, "容许过渡针已登记，不能列为返练")
        if slip(db, body.felt_code, body.ordinal):
            raise HTTPException(409, "此针已有复练签")
        judge = Boundary(reference_rows(db, strip["pattern"])).judge(row, strip["nominal_mm"])
        if judge["disposition"] != "candidate":
            raise HTTPException(409, "该针处于基准边界内")
        db.execute("""INSERT INTO practice_slips(felt_code,ordinal,score,assignment,issued_by,state)
                      VALUES (%s,%s,%s,%s,%s,'assigned')""",
                   (body.felt_code, body.ordinal, judge["score"], body.assignment, user["email"]))
        return slip(db, body.felt_code, body.ordinal)


@router.post("/{felt_code}/{ordinal}/verify")
def verify(felt_code: str, ordinal: int, body: VerificationInput, user=Depends(access("admin"))):
    with tx() as db:
        pending = slip(db, felt_code, ordinal, lock=True)
        if not pending:
            raise HTTPException(404, "找不到复练签")
        if pending["state"] != "assigned":
            raise HTTPException(409, "此复练签已经核销")
        original = felt(db, felt_code)
        followup = felt(db, body.followup_felt)
        if followup["code"] == original["code"] or followup["cohort"] != "exercise" or followup["pattern"] != original["pattern"]:
            raise HTTPException(409, "复练需提交另一块同线型练习毡")
        row = stitch(db, followup["code"], body.followup_ordinal, lock=True)
        if db.one("SELECT ordinal FROM practice_slips WHERE followup_felt=%s AND followup_ordinal=%s",
                  (followup["code"], body.followup_ordinal)):
            raise HTTPException(409, "该复练针已用于核销")
        judge = Boundary(reference_rows(db, followup["pattern"])).judge(row, followup["nominal_mm"])
        if judge["disposition"] != "usual":
            raise HTTPException(409, "复练针须落在基准边界内并且没有过渡豁免")
        db.execute("""UPDATE practice_slips SET state='verified',followup_felt=%s,followup_ordinal=%s
                      WHERE felt_code=%s AND ordinal=%s""", (followup["code"], row["ordinal"], felt_code, ordinal))
        return slip(db, felt_code, ordinal)
