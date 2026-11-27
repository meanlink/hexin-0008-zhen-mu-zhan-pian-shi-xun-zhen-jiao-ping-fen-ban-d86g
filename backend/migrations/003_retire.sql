ALTER TABLE felts ADD COLUMN retired_at TIMESTAMP NULL;

ALTER TABLE felts ADD COLUMN retired_by VARCHAR(150) NULL;

CREATE TABLE IF NOT EXISTS pattern_state (
    pattern VARCHAR(12) PRIMARY KEY,
    revision BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS boundary_jobs (
    job_id VARCHAR(36) PRIMARY KEY,
    felt_code VARCHAR(24) NOT NULL,
    pattern VARCHAR(12) NOT NULL,
    state VARCHAR(12) NOT NULL CHECK (state IN ('queued','running','waiting','done','failed','invalidated')),
    reason VARCHAR(300),
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX boundary_jobs_pattern ON boundary_jobs(pattern);

CREATE TABLE IF NOT EXISTS boundary_runs (
    id VARCHAR(36) PRIMARY KEY,
    job_id VARCHAR(36) NULL,
    felt_code VARCHAR(24) NOT NULL,
    pattern VARCHAR(12) NOT NULL,
    revision BIGINT NOT NULL,
    reference_count INTEGER NOT NULL,
    state VARCHAR(12) NOT NULL CHECK (state IN ('valid','invalidated')),
    reason VARCHAR(200),
    result TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    invalidated_at TIMESTAMP NULL
);

CREATE INDEX boundary_runs_pattern ON boundary_runs(pattern);

CREATE INDEX boundary_runs_felt ON boundary_runs(felt_code);

CREATE INDEX boundary_runs_job ON boundary_runs(job_id);

CREATE TABLE IF NOT EXISTS boundary_run_references (
    run_id VARCHAR(36) NOT NULL,
    felt_code VARCHAR(24) NOT NULL,
    PRIMARY KEY (run_id, felt_code)
);

CREATE INDEX boundary_run_references_felt ON boundary_run_references(felt_code);

CREATE TABLE IF NOT EXISTS slip_references (
    felt_code VARCHAR(24) NOT NULL,
    ordinal INTEGER NOT NULL,
    felt_ref VARCHAR(24) NOT NULL,
    PRIMARY KEY (felt_code, ordinal, felt_ref)
);

CREATE INDEX slip_references_felt_ref ON slip_references(felt_ref);

ALTER TABLE practice_slips ADD COLUMN boundary_revision BIGINT NULL;

ALTER TABLE practice_slips ADD COLUMN invalidated_at TIMESTAMP NULL;
