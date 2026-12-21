-- Safe to run repeatedly.
CREATE TABLE IF NOT EXISTS runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  trigger text NOT NULL CHECK (trigger IN ('schedule','manual')),
  status text NOT NULL DEFAULT 'running' CHECK (status IN ('running','succeeded','partial','failed')),
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  sources jsonb NOT NULL DEFAULT '[]',
  error text
);
-- The database itself guarantees that only one run is active.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_run ON runs (status) WHERE status = 'running';

CREATE TABLE IF NOT EXISTS question_groups (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  question text NOT NULL,
  theme text,
  mentions int NOT NULL,
  latest_date timestamptz NOT NULL,
  score double precision NOT NULL,
  content_recommended boolean NOT NULL DEFAULT false,
  recommendation_reason text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS signals (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source text NOT NULL,
  external_id text NOT NULL,
  url text NOT NULL,
  question text NOT NULL,
  excerpt text NOT NULL,
  posted_at timestamptz NOT NULL,
  collected_at timestamptz NOT NULL DEFAULT now(),
  refreshed_at timestamptz NOT NULL DEFAULT now(),
  group_id uuid REFERENCES question_groups(id) ON DELETE SET NULL,
  UNIQUE (source, external_id)
);
CREATE INDEX IF NOT EXISTS signals_group ON signals (group_id);

CREATE TABLE IF NOT EXISTS ai_answers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id uuid NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  model text NOT NULL,
  benchmark_version text NOT NULL,
  question_id text NOT NULL,
  question text NOT NULL,
  answer text,
  brands_mentioned text[] NOT NULL DEFAULT '{}',
  cited_urls text[] NOT NULL DEFAULT '{}',
  cited_domains text[] NOT NULL DEFAULT '{}',
  status text NOT NULL CHECK (status IN ('ok','failed')),
  error text,
  asked_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, model, question_id)
);

CREATE TABLE IF NOT EXISTS content_drafts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  group_id uuid NOT NULL REFERENCES question_groups(id) ON DELETE CASCADE,
  format text NOT NULL CHECK (format IN ('faq','blog_section','comparison')),
  title text NOT NULL,
  markdown text NOT NULL,
  source_urls text[] NOT NULL,
  claims_check text NOT NULL CHECK (claims_check IN ('passed','needs_review')),
  created_at timestamptz NOT NULL DEFAULT now()
);
