-- Separates drafts written by the weekly AI step from drafts edited and fact-checked in the repository.
ALTER TABLE content_drafts ADD COLUMN origin text NOT NULL DEFAULT 'ai' CHECK (origin IN ('ai', 'edited'));
ALTER TABLE content_drafts DROP CONSTRAINT content_drafts_question_group_id_run_id_key;
ALTER TABLE content_drafts ADD UNIQUE (question_group_id, run_id, origin);
