import numpy as np
from fastapi import HTTPException
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from infra.db import tx
from needle.ledger import felt, reference_rows, samples
from needle.measurements import vector


class Boundary:
    def __init__(self, rows):
        self.count = len(rows)
        if self.count < 8:
            raise HTTPException(422, "该练习线型至少需要八个已确认基准针脚")
        vectors = np.asarray([vector(row, row["nominal_mm"]) for row in rows])
        if np.linalg.matrix_rank(vectors - vectors.mean(axis=0)) < 2:
            raise HTTPException(422, "基准针脚几何分布不足以估计边界")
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


def compute(payload):
    with tx() as db:
        strip = felt(db, payload["felt"])
        if strip["cohort"] != "exercise":
            raise HTTPException(409, "目标须为练习毡")
        model = Boundary(reference_rows(db, strip["pattern"]))
        needles = [model.judge(row, strip["nominal_mm"]) for row in samples(db, strip["code"])]
        return {"felt": strip["code"], "pattern": strip["pattern"], "reference_count": model.count,
                "needles": needles}
