from itertools import product

from needle.ledger import FELT_FIELDS, STITCH_FIELDS, put


def seed(db):
    for code, lesson, pattern, cohort, nominal in (
        ("REF-L", "等距基准直线", "straight", "reference", 5),
        ("REF-C", "等距基准弧线", "curve", "reference", 5),
        ("REF-L2", "二组基准直线", "straight", "reference", 5),
        ("F-11", "实训一组·直线段", "straight", "exercise", 5),
        ("F-12", "课后重描·直线段", "straight", "exercise", 5),
        ("F-21", "实训二组·弧线段", "curve", "exercise", 5),
    ):
        if not db.one("SELECT code FROM felts WHERE code=%s", (code,)):
            put(db, "felts", FELT_FIELDS, dict(zip(FELT_FIELDS, (code, lesson, pattern, cohort, nominal))))
    reference = list(product((4.8, 5.2), (-.12, .12), (.95, 1.05))) + [(5, 0, 1), (5.03, .01, 1.02)]
    sample = {
        "REF-L": [(*row, "normal") for row in reference],
        "REF-L2": [(pitch + .01, offset - .01, tension, "normal") for pitch, offset, tension in reference],
        "REF-C": [(pitch, offset + .11, tension, "normal") for pitch, offset, tension in reference],
        "F-11": [(5, 0, 1, "unchecked"), (8.2, 2, 1.8, "unchecked"), (7.7, -1.6, 1.7, "transition"),
                 (5.04, .03, 1.02, "unchecked")],
        "F-12": [(5, 0, 1, "unchecked"), (5.02, .02, 1.02, "unchecked"), (7.2, .9, .88, "unchecked")],
        "F-21": [(5.03, .11, 1.01, "unchecked"), (5.44, .12, .91, "unchecked")],
    }
    for code, marks in sample.items():
        for ordinal, (pitch, offset, tension, label) in enumerate(marks, 1):
            if not db.one("SELECT ordinal FROM stitches WHERE felt_code=%s AND ordinal=%s", (code, ordinal)):
                data = (code, ordinal, pitch, offset, tension, label, "admin@demo.test")
                put(db, "stitches", STITCH_FIELDS, dict(zip(STITCH_FIELDS, data)))
    return {table: db.one(f"SELECT COUNT(*) AS n FROM {table}")["n"]
            for table in ("felts", "stitches", "practice_slips")}
