# PostgreSQL relationships

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](storage.svg)

The diagram shows physical tables and selected columns, including every primary and foreign key. Lines represent database constraints only.

```mermaid
erDiagram
  signals ||--o| group_signals : participates
  question_groups ||--o{ group_signals : groups
  question_groups ||--o{ content_drafts : supports
  pipeline_runs ||--o{ content_drafts : records
  pipeline_runs ||--o{ trust_insights : records
  pipeline_runs ||--o{ ai_answers : measures
  benchmark_questions ||--o{ ai_answers : prompts
  ai_answers ||--o{ brand_mentions : yields
  signals {
    uuid id PK
    text source
    text external_id
    text canonical_url UK
    text content_hash
    jsonb provenance
  }
  group_signals {
    uuid group_id PK, FK
    uuid signal_id PK, FK, UK
  }
  question_groups {
    uuid group_id PK
    text canonical_question
    text intent
    text category
  }
  pipeline_runs {
    uuid run_id PK
    text trigger
    text status
    timestamptz started_at
    timestamptz finished_at
    jsonb counters
    jsonb errors
  }
  benchmark_questions {
    text question_id PK
    text question_text
    int version
    boolean active
  }
  ai_answers {
    uuid answer_id PK
    uuid run_id FK
    text question_id FK
    text model
    text status
    text raw_answer
    jsonb citations
    text error
  }
  brand_mentions {
    uuid answer_id PK, FK
    text brand PK
    boolean mentioned
    boolean recommended
    text context
  }
  trust_insights {
    uuid insight_id PK
    uuid run_id FK
    text concern_category
    uuid[] supporting_group_ids
    uuid[] evidence
  }
  content_drafts {
    uuid draft_id PK
    uuid question_group_id FK
    uuid run_id FK
    text origin
    text markdown
    text[] evidence_links
    text review_status
  }
  schema_migrations {
    text name PK
    timestamptz applied_at
  }
```

**Keys and history**  Multiple PK labels in one table form a composite primary key. A signal has at most one membership. Drafts can preserve an otherwise empty group. Each answer belongs to one run and one fixed question. Valid answers generate six brand records, failed answers generate none.

| Table | Additional unique combination |
|---|---|
| signals | source, external_id |
| benchmark_questions | version, question_text |
| ai_answers | run_id, model, question_id |
| trust_insights | run_id, concern_category |
| content_drafts | question_group_id, run_id, origin |

The partial unique index on pipeline_runs allows one running row. The question_group_stats view computes current rankings. Evidence and group ID arrays are application references without foreign keys. Citations are JSONB on the answer. There is no separate citation, recommendation or brand table.

See the [numbered migrations](../../backend/app/migrations/) and the [migration ledger initializer](../../backend/app/database/migrate.py).
