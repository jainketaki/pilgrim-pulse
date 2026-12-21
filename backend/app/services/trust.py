"""Looks for trust concerns in collected posts. The categories are hypotheses to test, not findings."""
import re
from dataclasses import dataclass

from ..database import Database


@dataclass(frozen=True)
class Concern:
    pattern: str
    severity: str  # our editorial view of how much this could hurt trust; it is not measured
    action: str


CONCERNS = {
    "ingredient transparency": Concern(
        r"\b(?:(?:what|which|list of|hidden|full) ingredients?|sul(?:ph|f)ates?|parabens?|silicones?|chemicals?|side effects?|toxic|safe to use)\b", "medium",
        "Publish a plain-language ingredient list with the purpose of each active."),
    "brand-origin confusion": Concern(
        r"\b(?:indian brand|made in|which country|korean brand|french brand|owned by)\b", "low",
        "State clearly where the brand is based and where products are made."),
    "advertising credibility": Concern(
        r"\b(?:scam|fake|paid (?:review|promotion)|sponsored|misleading|false claims?|supposed to|claim(?:s|ed|ing)? (?:to|that)|advert\w*|"
        r"(?:really|actually) (?:works?|worked|help\w*|needed|effective))\b", "high",
        "Say what evidence exists for each claim, show realistic results and label paid promotion."),
    "affordability": Concern(
        r"\b(?:price|expensive|cheap|afford\w*|budget|cost|worth (?:it|the money))\b", "medium",
        "Explain cost per use and offer smaller packs."),
    "inclusive haircare": Concern(
        r"\b(?:curly|coily|wavy|frizzy|grey|gray|postpartum|pregnan\w+|menopaus\w+|teen\w*)\b", "medium",
        "Create guidance for the specific hair types and life stages people mention."),
    "product dissatisfaction": Concern(
        r"\b(?:did(?:n't| not) work|no results?|waste of money|made it worse|increased my hair|refund|disappointed)\b", "high",
        "Set expectations early and give unhappy customers a visible way to get help."),
}


def confidence(matches: int) -> str:
    return "low" if matches < 3 else "medium" if matches < 10 else "high"


def refresh(db: Database, run_id) -> int:
    """Saves one insight per concern that has evidence. Concerns without evidence get no row."""
    with db.transaction() as conn:
        rows = conn.execute("""SELECT s.id, s.question_text || ' ' || s.normalized_text AS text, gs.group_id
                               FROM signals s JOIN group_signals gs ON gs.signal_id = s.id
                               ORDER BY s.published_at DESC, s.id""").fetchall()
        saved = 0
        for category, concern in CONCERNS.items():
            found = [r for r in rows if re.search(concern.pattern, r["text"], re.I)]
            if found:
                conn.execute("""INSERT INTO trust_insights (run_id, concern_category, supporting_group_ids, evidence,
                                  severity, confidence, suggested_action) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                             (run_id, category, list(dict.fromkeys(r["group_id"] for r in found)), [r["id"] for r in found],
                              concern.severity, confidence(len(found)), concern.action))
                saved += 1
    return saved


def latest(db: Database) -> dict:
    """Insights from the newest run that saved any, with evidence text read live from stored posts."""
    items = db.query("""SELECT * FROM trust_insights WHERE run_id = (SELECT run_id FROM trust_insights JOIN pipeline_runs
                          USING (run_id) ORDER BY started_at DESC LIMIT 1) ORDER BY cardinality(evidence) DESC, concern_category""")
    posts = {r["id"]: r for r in db.query("SELECT * FROM signals WHERE id = ANY(%s::uuid[])",
                                          ([e for i in items for e in i["evidence"]],))}
    for item in items:
        found = [posts[e] for e in item["evidence"] if e in posts]
        item["evidence_count"], item["evidence"] = len(found), found[:5]
    seen = {i["concern_category"] for i in items}
    return {"items": items, "total": len(items), "no_evidence": [c for c in CONCERNS if c not in seen]}
