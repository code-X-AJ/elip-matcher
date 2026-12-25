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