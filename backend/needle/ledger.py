from fastapi import HTTPException

FELT_FIELDS = ("code", "lesson", "pattern", "cohort", "nominal_mm")
STITCH_FIELDS = ("felt_code", "ordinal", "pitch_mm", "offset_mm", "tension_n", "label", "annotated_by")


def put(db, table, fields, row):
    placeholders = ", ".join("%s" for _ in fields)
    db.execute(f"INSERT INTO {table} ({', '.join(fields)}) VALUES ({placeholders})",
               tuple(row[name] for name in fields))


def felt(db, code, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    row = db.one("SELECT * FROM felts WHERE code=%s" + suffix, (code,))
    if not row:
        raise HTTPException(404, "找不到练习毡")
    return row


def stitch(db, code, ordinal, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    row = db.one("SELECT * FROM stitches WHERE felt_code=%s AND ordinal=%s" + suffix, (code, ordinal))
    if not row:
        raise HTTPException(404, "找不到针脚标注")
    return row


def samples(db, felt_code):
    return db.all("SELECT * FROM stitches WHERE felt_code=%s ORDER BY ordinal", (felt_code,))


def reference_rows(db, pattern):
    return db.all("""SELECT s.*,f.nominal_mm FROM stitches s JOIN felts f ON f.code=s.felt_code
                     WHERE f.cohort='reference' AND f.pattern=%s AND f.retired_at IS NULL
                       AND s.label='normal'
                     ORDER BY s.felt_code,s.ordinal""", (pattern,))


def reference_felts(db, pattern):
    return db.all("""SELECT f.code, f.lesson, f.pattern, f.nominal_mm, f.retired_at, f.retired_by,
                            (SELECT COUNT(*) FROM stitches s WHERE s.felt_code=f.code) AS needle_count
                     FROM felts f WHERE f.cohort='reference' AND f.pattern=%s
                     ORDER BY f.code""", (pattern,))


def pattern_revision(db, pattern, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    row = db.one("SELECT revision FROM pattern_state WHERE pattern=%s" + suffix, (pattern,))
    if not row:
        db.execute("INSERT INTO pattern_state(pattern, revision) VALUES (%s, 0)", (pattern,))
        return 0
    return int(row["revision"])


def bump_revision(db, pattern):
    db.execute("UPDATE pattern_state SET revision=revision+1 WHERE pattern=%s", (pattern,))


def slip(db, felt_code, ordinal, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    return db.one("SELECT * FROM practice_slips WHERE felt_code=%s AND ordinal=%s" + suffix,
                  (felt_code, ordinal))
