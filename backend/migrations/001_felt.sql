CREATE TABLE IF NOT EXISTS felts (
    code VARCHAR(24) PRIMARY KEY,
    lesson VARCHAR(70) NOT NULL,
    pattern VARCHAR(12) NOT NULL CHECK (pattern IN ('straight','curve')),
    cohort VARCHAR(12) NOT NULL CHECK (cohort IN ('reference','exercise')),
    nominal_mm DOUBLE NOT NULL CHECK (nominal_mm BETWEEN 1 AND 20)
);
CREATE TABLE IF NOT EXISTS stitches (
    felt_code VARCHAR(24) NOT NULL,
    ordinal INTEGER NOT NULL CHECK (ordinal BETWEEN 1 AND 100),
    pitch_mm DOUBLE NOT NULL CHECK (pitch_mm > 0),
    offset_mm DOUBLE NOT NULL,
    tension_n DOUBLE NOT NULL CHECK (tension_n > 0),
    label VARCHAR(12) NOT NULL CHECK (label IN ('normal','unchecked','transition')),
    annotated_by VARCHAR(150) NOT NULL,
    PRIMARY KEY (felt_code,ordinal),
    FOREIGN KEY (felt_code) REFERENCES felts(code)
);
