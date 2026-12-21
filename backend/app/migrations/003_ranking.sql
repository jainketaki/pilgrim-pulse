-- Ranking and content eligibility, still defined in one place.
-- Scores are compared at two decimals: among old posts, smaller differences are only a few months of age.
-- Ties go to the group whose source posts were viewed most.
-- Content is recommended for groups with repeated demand that a cosmetics brand can responsibly answer, so
-- prescription drugs, surgery and medical conditions are excluded.
DROP VIEW question_group_stats;
CREATE VIEW question_group_stats WITH (security_invoker = true) AS
SELECT r.*, r.rank <= 15 AND r.mentions >= 2 AND r.canonical_question !~*
  '\y(finasteride|dutasteride|minoxidil|monistat|dht|transplant\w*|laser|alopecia|chemo\w*|drugs?|hypothermia|diagnos\w*|male pattern|(fe)?male bald\w*)\y'
  AS content_recommended
FROM (
  SELECT t.*, row_number() OVER (ORDER BY round(score::numeric, 2) DESC, mentions DESC, views DESC,
                                 canonical_question COLLATE "C") AS rank
  FROM (
    SELECT g.group_id, g.canonical_question, g.intent, g.category, g.created_at,
           count(*)::int AS mentions,
           max(s.published_at) AS latest_at,
           sum(coalesce((s.provenance->>'views')::bigint, 0))::bigint AS views,
           round(sum(0.2 + 0.8 * power(0.5::float8,
             greatest(extract(epoch FROM now() - s.published_at)::float8, 0) / 86400 / 180))::numeric, 4)::float8 AS score
    FROM question_groups g JOIN group_signals gs USING (group_id) JOIN signals s ON s.id = gs.signal_id
    GROUP BY g.group_id
  ) t
) r;
