-- Foundation schema. Applied once by app/database/migrate.py, inside a transaction.

CREATE TABLE signals (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source text NOT NULL CHECK (source IN ('stackexchange', 'youtube', 'reddit')),
  external_id text NOT NULL,
  canonical_url text NOT NULL CHECK (canonical_url ~ '^https?://'),
  question_text text NOT NULL,
  normalized_text text NOT NULL,
  published_at timestamptz NOT NULL,
  collected_at timestamptz NOT NULL DEFAULT now(),
  refreshed_at timestamptz NOT NULL DEFAULT now(),
  provenance jsonb NOT NULL,
  content_hash text NOT NULL,
  -- The same post can never be stored twice.
  UNIQUE (source, external_id),
  UNIQUE (canonical_url)
);
-- Not unique on purpose: two people asking the same thing in the same words are two mentions.
CREATE INDEX signals_content_hash ON signals (content_hash);
CREATE INDEX signals_published_at ON signals (published_at DESC);

CREATE TABLE question_groups (
  group_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_question text NOT NULL,
  intent text NOT NULL CHECK (intent IN ('product_choice', 'effectiveness', 'cause', 'how_to', 'safety', 'other')),
  category text NOT NULL CHECK (category IN ('hair_fall', 'hair_growth')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE group_signals (
  group_id uuid NOT NULL REFERENCES question_groups ON DELETE CASCADE,
  signal_id uuid NOT NULL REFERENCES signals ON DELETE CASCADE,
  PRIMARY KEY (group_id, signal_id),
  UNIQUE (signal_id) -- a post counts towards one group only
);

-- A changed question gets a new question_id and version; existing rows are never reworded.
CREATE TABLE benchmark_questions (
  question_id text PRIMARY KEY,
  question_text text NOT NULL,
  version int NOT NULL CHECK (version > 0),
  active boolean NOT NULL DEFAULT true,
  UNIQUE (version, question_text)
);

CREATE TABLE pipeline_runs (
  run_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  trigger text NOT NULL CHECK (trigger IN ('schedule', 'manual')),
  status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'succeeded', 'partial', 'failed')),
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  counters jsonb NOT NULL DEFAULT '{}',
  errors jsonb NOT NULL DEFAULT '[]',
  CHECK ((status = 'running') = (finished_at IS NULL))
);
-- The database allows only one running row, whichever machine starts it.
CREATE UNIQUE INDEX pipeline_runs_one_active ON pipeline_runs (status) WHERE status = 'running';
CREATE INDEX pipeline_runs_started_at ON pipeline_runs (started_at DESC);

CREATE TABLE ai_answers (
  answer_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id uuid NOT NULL REFERENCES pipeline_runs ON DELETE CASCADE,
  model text NOT NULL,
  question_id text NOT NULL REFERENCES benchmark_questions,
  raw_answer text,
  status text NOT NULL CHECK (status IN ('ok', 'failed')),
  error text,
  latency_ms int NOT NULL CHECK (latency_ms >= 0),
  citations jsonb NOT NULL DEFAULT '[]', -- [{url, title}] exactly as the provider returned them
  asked_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, model, question_id),
  CHECK ((status = 'ok') = (raw_answer IS NOT NULL))
);

-- One row per tracked brand for every valid answer, including brands that were absent.
CREATE TABLE brand_mentions (
  answer_id uuid NOT NULL REFERENCES ai_answers ON DELETE CASCADE,
  brand text NOT NULL,
  mentioned boolean NOT NULL,
  recommended boolean NOT NULL,
  context text,
  PRIMARY KEY (answer_id, brand),
  CHECK (mentioned OR NOT recommended),
  CHECK (mentioned = (context IS NOT NULL))
);
CREATE INDEX brand_mentions_brand ON brand_mentions (brand) WHERE mentioned;

CREATE TABLE trust_insights (
  insight_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id uuid NOT NULL REFERENCES pipeline_runs ON DELETE CASCADE,
  concern_category text NOT NULL,
  supporting_group_ids uuid[] NOT NULL CHECK (cardinality(supporting_group_ids) > 0),
  -- Signal ids only. Text is joined when read, so deleted posts disappear here too.
  evidence uuid[] NOT NULL CHECK (cardinality(evidence) > 0),
  severity text NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
  confidence text NOT NULL CHECK (confidence IN ('low', 'medium', 'high')),
  suggested_action text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, concern_category)
);

CREATE TABLE content_drafts (
  draft_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  question_group_id uuid NOT NULL REFERENCES question_groups ON DELETE CASCADE,
  run_id uuid NOT NULL REFERENCES pipeline_runs ON DELETE CASCADE,
  format text NOT NULL CHECK (format IN ('faq', 'blog_section', 'comparison')),
  title text NOT NULL,
  markdown text NOT NULL,
  evidence_links text[] NOT NULL CHECK (cardinality(evidence_links) > 0),
  review_status text NOT NULL DEFAULT 'pending_review'
    CHECK (review_status IN ('pending_review', 'needs_changes', 'approved', 'rejected')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (question_group_id, run_id)
);
CREATE INDEX content_drafts_run ON content_drafts (run_id);

-- The only place where mentions, score and rank are defined.
-- A post is worth 1 when new. 80% of that halves every 180 days; 20% never fades.
CREATE VIEW question_group_stats WITH (security_invoker = true) AS
SELECT t.*, row_number() OVER (ORDER BY score DESC, mentions DESC, canonical_question COLLATE "C") AS rank
FROM (
  SELECT g.group_id, g.canonical_question, g.intent, g.category, g.created_at,
         count(*)::int AS mentions,
         max(s.published_at) AS latest_at,
         round(sum(0.2 + 0.8 * power(0.5::float8,
           greatest(extract(epoch FROM now() - s.published_at)::float8, 0) / 86400 / 180))::numeric, 4)::float8 AS score
  FROM question_groups g JOIN group_signals gs USING (group_id) JOIN signals s ON s.id = gs.signal_id
  GROUP BY g.group_id
) t;

-- Supabase publishes tables through its own web API. Row level security with no policies closes
-- that door: only this backend, which connects as the table owner, can read or write.
ALTER TABLE signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE question_groups ENABLE ROW LEVEL SECURITY;
ALTER TABLE group_signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE benchmark_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE pipeline_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE brand_mentions ENABLE ROW LEVEL SECURITY;
ALTER TABLE trust_insights ENABLE ROW LEVEL SECURITY;
ALTER TABLE content_drafts ENABLE ROW LEVEL SECURITY;
