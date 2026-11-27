CREATE TABLE IF NOT EXISTS practice_slips (
    felt_code VARCHAR(24) NOT NULL,
    ordinal INTEGER NOT NULL,
    score DOUBLE NOT NULL CHECK (score < 0),
    assignment VARCHAR(100) NOT NULL,
    issued_by VARCHAR(150) NOT NULL,
    state VARCHAR(10) NOT NULL CHECK (state IN ('assigned','verified')),
    followup_felt VARCHAR(24),
    followup_ordinal INTEGER,
    CHECK ((state='assigned' AND followup_felt IS NULL AND followup_ordinal IS NULL) OR
           (state='verified' AND followup_felt IS NOT NULL AND followup_ordinal IS NOT NULL)),
    PRIMARY KEY (felt_code,ordinal),
    FOREIGN KEY (felt_code,ordinal) REFERENCES stitches(felt_code,ordinal),
    FOREIGN KEY (followup_felt,followup_ordinal) REFERENCES stitches(felt_code,ordinal),
    UNIQUE (followup_felt,followup_ordinal)
);
