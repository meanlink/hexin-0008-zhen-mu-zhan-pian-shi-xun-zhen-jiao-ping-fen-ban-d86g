from fastapi import APIRouter, Depends, HTTPException

from infra.auth import access
from infra.db import tx
from needle.boundary import Boundary
from needle.reference import boundary_problem
from needle.ledger import felt, pattern_revision, reference_rows, slip, stitch
from needle.measurements import PracticeInput, VerificationInput

router = APIRouter(prefix="/practice")


def fit_current(db, pattern):
    rows = reference_rows(db, pattern)
    problem = boundary_problem(rows)
    if problem:
        raise HTTPException(409, "该线型回看与签发已暂停，补足基准后自动恢复（" + problem + "）")
    return Boundary(rows), rows


def locked_fit(db, pattern):
    """Fit while holding the pattern generation lock: the revision and the
    reference rows are read in one consistent, serialized snapshot."""
    revision = pattern_revision(db, pattern, lock=True)
    model, rows = fit_current(db, pattern)
    return revision, model, rows


@router.get("")
def queue(user=Depends(access())):
    with tx() as db:
        rows = db.all("""SELECT p.*, f.lesson, f.pattern FROM practice_slips p JOIN felts f ON p.felt_code=f.code
                         ORDER BY p.state,p.felt_code,p.ordinal""")
        return [{**row, "active": row["invalidated_at"] is None} for row in rows]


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
        # Hold the generation lock across the fit and the insert so a retirement
        # cannot land in between: the stored score is pinned to this revision.
        revision, model, rows = locked_fit(db, strip["pattern"])
        judge = model.judge(row, strip["nominal_mm"])
        if judge["disposition"] != "candidate":
            raise HTTPException(409, "该针处于基准边界内")
        db.execute("""INSERT INTO practice_slips(felt_code,ordinal,score,assignment,issued_by,state,boundary_revision)
                      VALUES (%s,%s,%s,%s,%s,'assigned',%s)""",
                   (body.felt_code, body.ordinal, judge["score"], body.assignment, user["email"], revision))
        for reference in rows:
            if not db.one("""SELECT felt_ref FROM slip_references
                             WHERE felt_code=%s AND ordinal=%s AND felt_ref=%s""",
                          (body.felt_code, body.ordinal, reference["felt_code"])):
                db.execute("""INSERT INTO slip_references(felt_code, ordinal, felt_ref)
                              VALUES (%s,%s,%s)""",
                           (body.felt_code, body.ordinal, reference["felt_code"]))
        return slip(db, body.felt_code, body.ordinal)


@router.post("/{felt_code}/{ordinal}/verify")
def verify(felt_code: str, ordinal: int, body: VerificationInput, user=Depends(access("admin"))):
    with tx() as db:
        pending = slip(db, felt_code, ordinal, lock=True)
        if not pending:
            raise HTTPException(404, "找不到复练签")
        if pending["invalidated_at"] is not None:
            raise HTTPException(409, "该复练签的分数因基准停用已失效，不能核销")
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
        _, model, _ = locked_fit(db, followup["pattern"])
        judge = model.judge(row, followup["nominal_mm"])
        if judge["disposition"] != "usual":
            raise HTTPException(409, "复练针须落在基准边界内并且没有过渡豁免")
        db.execute("""UPDATE practice_slips SET state='verified',followup_felt=%s,followup_ordinal=%s
                      WHERE felt_code=%s AND ordinal=%s""", (followup["code"], row["ordinal"], felt_code, ordinal))
        return slip(db, felt_code, ordinal)
