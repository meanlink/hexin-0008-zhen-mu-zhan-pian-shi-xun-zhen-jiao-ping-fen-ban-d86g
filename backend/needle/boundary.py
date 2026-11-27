import numpy as np
from fastapi import HTTPException
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from infra.db import tx
from needle import reviews
from needle.ledger import felt, pattern_revision, reference_rows, samples
from needle.measurements import vector
from needle.reference import boundary_problem

MAX_ATTEMPTS = 5


class Boundary:
    def __init__(self, rows):
        problem = boundary_problem(rows)
        if problem:
            raise HTTPException(422, problem)
        self.count = len(rows)
        vectors = np.asarray([vector(row, row["nominal_mm"]) for row in rows])
        self.scaler = StandardScaler().fit(vectors)
        self.model = OneClassSVM(kernel="rbf", gamma="scale", nu=.15).fit(self.scaler.transform(vectors))

    def judge(self, row, nominal):
        coords = self.scaler.transform([vector(row, nominal)])
        value = float(self.model.decision_function(coords)[0])
        if row["label"] == "transition":
            disposition = "exempt"
        else:
            disposition = "candidate" if value < 0 else "usual"
        return {"ordinal": row["ordinal"], "score": value, "disposition": disposition,
                "standard": [float(x) for x in coords[0]], "label": row["label"]}


def compute(payload, job_id):
    with tx() as db:
        strip = felt(db, payload["felt"])
        if strip["cohort"] != "exercise":
            raise HTTPException(409, "目标须为练习毡")
        pattern = strip["pattern"]
        revision = pattern_revision(db, pattern)
        rows = reference_rows(db, pattern)
        needles = samples(db, strip["code"])

    problem = boundary_problem(rows)
    if problem:
        wake = False
        with tx() as db:
            wake = reviews.park_or_retry(db, job_id, strip["code"], pattern, "基准不足：" + problem)
        if wake:
            reviews.requeue(job_id, strip["code"])
        return None

    model = Boundary(rows)
    result = {"felt": strip["code"], "pattern": pattern, "reference_count": model.count,
              "revision": revision,
              "needles": [model.judge(row, strip["nominal_mm"]) for row in needles]}

    wake = False
    with tx() as db:
        if reviews.commit_run(db, job_id, strip["code"], pattern, revision,
                              sorted({row["felt_code"] for row in rows}), model.count, result):
            return result
        # A retirement changed the reference generation while we were fitting.
        # This score is stale: never show or reuse it, recompute or wait instead.
        if reviews.attempts(db, job_id) >= MAX_ATTEMPTS:
            reviews.finish(db, job_id, "failed", "基准毡刚刚变动，请重新发起回看")
            return None
        latest = reference_rows(db, pattern)
        problem = boundary_problem(latest)
        if problem:
            wake = reviews.park_or_retry(db, job_id, strip["code"], pattern, "基准不足：" + problem)
        else:
            reviews.retry(db, job_id)
            wake = True

    if wake:
        reviews.requeue(job_id, strip["code"])
    return None

