-- SimRunner database schema (Day 3).
-- Load it with:  docker exec -it simrunner-db psql -U postgres -f /db/schema.sql
-- The DROPs make the file re-runnable while you iterate on the design.

DROP TABLE IF EXISTS job_results;
DROP TABLE IF EXISTS jobs;
DROP TABLE IF EXISTS simulations;


-- simulations: unique name per user
CREATE TABLE simulations (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     TEXT NOT NULL,
    name        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),

    UNIQUE (user_id, name)
);


-- jobs: one run of a simulation
CREATE TABLE jobs (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id    BIGINT NOT NULL REFERENCES simulations(id) ON DELETE CASCADE,
    status           TEXT NOT NULL DEFAULT 'queued'
                         CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
    parameters       JSONB NOT NULL DEFAULT '{}',
    idempotency_key  TEXT UNIQUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at       TIMESTAMPTZ,
    finished_at      TIMESTAMPTZ,

    CHECK (finished_at IS NULL OR started_at IS NOT NULL)
);


-- job_results: the statistics a job computed, at most one row per result
CREATE TABLE job_results (
    job_id     UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    output     INTEGER NOT NULL CHECK (output >= 0),
    part       TEXT NOT NULL,
    attribute  TEXT NOT NULL CHECK (attribute IN ('pressure', 'velocity')),
    stat       TEXT NOT NULL CHECK (stat IN ('min', 'max', 'average', 'median', 'p95')),
    value      DOUBLE PRECISION NOT NULL,
    count      BIGINT NOT NULL CHECK (count > 0),

    PRIMARY KEY (job_id, output, part, attribute, stat)
);

-- Serves "the 20 latest jobs of one simulation" without a sort
CREATE INDEX jobs_simulation_created_idx ON jobs (simulation_id, created_at DESC);