CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS jobs (
  id           SERIAL PRIMARY KEY,
  source_url   TEXT UNIQUE NOT NULL,
  source       TEXT,
  title        TEXT NOT NULL,
  company      TEXT,
  location     TEXT,
  job_type     TEXT,
  description  TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  embedding    vector(384),
  updated_at   TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS jobs_embedding_idx
  ON jobs USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS profiles (
  id           SERIAL PRIMARY KEY,
  wants        TEXT[],
  never_takes  TEXT[],
  location     TEXT,
  job_type     TEXT,
  raw_intake   JSONB,
  embedding    vector(384),
  created_at   TIMESTAMPTZ DEFAULT now()
);



CREATE TABLE IF NOT EXISTS job_sentences (
  job_id INT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  idx    INT NOT NULL,
  text   TEXT NOT NULL,
  PRIMARY KEY (job_id, idx)
);

CREATE TABLE IF NOT EXISTS job_cards (
  job_id                  INT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
  text_hash               TEXT NOT NULL,
  prompt_version          INT NOT NULL,
  model                   TEXT NOT NULL,
  card                    JSONB NOT NULL,
  support                 JSONB NOT NULL DEFAULT '{}',
  build_prompt_tokens     INT NOT NULL DEFAULT 0,
  build_completion_tokens INT NOT NULL DEFAULT 0,
  build_total_tokens      INT NOT NULL DEFAULT 0,
  built_at                TIMESTAMPTZ NOT NULL DEFAULT now()
);