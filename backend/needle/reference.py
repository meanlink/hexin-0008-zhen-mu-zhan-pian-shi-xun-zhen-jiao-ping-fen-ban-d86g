import numpy as np

from needle.measurements import vector

MIN_REFERENCE = 8


def boundary_problem(rows):
    """Return why the pattern's reference set cannot be fitted, or None if it can."""
    if len(rows) < MIN_REFERENCE:
        return f"该线型至少需要 {MIN_REFERENCE} 个已确认基准针脚，当前仅 {len(rows)} 个"
    vectors = np.asarray([vector(row, row["nominal_mm"]) for row in rows])
    if np.linalg.matrix_rank(vectors - vectors.mean(axis=0)) < 2:
        return "基准针脚几何分布不足以估计边界"
    return None
