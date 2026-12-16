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

