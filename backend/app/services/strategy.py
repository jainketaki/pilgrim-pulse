"""Joins the written analysis in strategy.json with live numbers from the database.

The text is an analyst's work and carries a review date. Every count is calculated when it is read.
"""
import json
import re
from pathlib import Path

from ..database import Database
from . import trust
from .brands import BRANDS

SOURCE = Path(__file__).parents[1] / "strategy.json"
WINDOW_DAYS = 35  # about five weekly runs, enough to smooth out single answers
EVIDENCE = {"consumer_post": "Consumer post", "brand_page": "Brand website", "ai_answer": "AI answer"}


def question_visibility(db: Database, topics: dict[str, str]) -> list[dict]:
    """Per benchmark question: Pilgrim, the most named competitor, related consumer posts and a content priority.

    Every benchmark question is a buying question about hair care, so intent and relevance are already met. The
    priority is 70% visibility gap and 30% consumer evidence (full marks at 5 posts).
    """
    posts = [r["text"] for r in db.query("SELECT question_text || ' ' || normalized_text AS text FROM signals")]
    rows = db.query("""SELECT q.question_id, q.question_text, m.brand, count(*)::int AS answers,
                              (count(*) FILTER (WHERE m.mentioned))::int AS named
                       FROM benchmark_questions q JOIN ai_answers a USING (question_id) JOIN pipeline_runs r USING (run_id)
                       JOIN brand_mentions m USING (answer_id)
                       WHERE q.active AND a.status = 'ok' AND r.status <> 'running'
                         AND r.started_at > now() - make_interval(days => %s)
                       GROUP BY 1, 2, 3 ORDER BY 1""", (WINDOW_DAYS,))
    questions: dict[str, dict] = {}
    for r in rows:
        item = questions.setdefault(r["question_id"], {"question_id": r["question_id"], "question_text": r["question_text"],
                                                       "answers": r["answers"], "named": {}})
        item["named"][r["brand"]] = r["named"]
    result = []
    for item in questions.values():
        named = item.pop("named")
        rival = max((b for b in BRANDS if b != "Pilgrim"), key=lambda b: named.get(b, 0))
        found = named.get(rival, 0)
        ours = named.get("Pilgrim", 0)
        related = sum(bool(re.search(topics[item["question_id"]], p, re.I)) for p in posts) if item["question_id"] in topics else 0
        score = round(70 * max(found - ours, 0) / item["answers"] + 30 * min(related, 5) / 5)
        result.append({**item, "pilgrim_answers": ours, "related_posts": related, "content_priority": score, "top_competitor": rival if found else None,
                       "top_competitor_answers": found})
    return sorted(result, key=lambda q: (-q["content_priority"], q["question_id"]))


def report(db: Database) -> dict:
    written = json.loads(SOURCE.read_text(encoding="utf8"))
    visibility = {q["question_id"]: q for q in question_visibility(db, written["topics"])}
    posts = {t["concern_category"]: t["evidence_count"] for t in trust.latest(db)["items"]}
    items = [{**i, "consumer_posts": posts.get(i["theme"], 0) if i["theme"] else None,
              "questions": [visibility[q] for q in i["questions"] if q in visibility]} for i in written["items"]]
    return {"reviewed_on": written["reviewed_on"], "window_days": WINDOW_DAYS, "items": items,
            "opportunities": list(visibility.values())}


def markdown(db: Database) -> str:
    data = report(db)
    lines = ["# Strategic recommendations for Pilgrim haircare", "",
             f"Written analysis reviewed on {data['reviewed_on']}. Visibility covers valid AI answers from the last {WINDOW_DAYS} days.", "",
             "- **Observed** means the collected data shows it. **Hypothesis** means it still needs checking with customers.",
             "- Consumer posts are about haircare in general. None is a complaint about Pilgrim.",
             "- Models without web search answer from memory. They indicate visibility, and are not live search rankings.",
             "- Pilgrim's website shows what the brand says, not independent proof. None of these actions has been carried out.",
             "- **Web research** marks supplementary findings read by hand. Sources and limits are in `PUBLIC_WEB_RESEARCH.md`.", ""]
    lines += ["## Action matrix", "", "| Concern | Evidence | Visibility gap | Business improvement | Content | KPI |", "|---|---|---|---|---|---|"]
    for i in data["items"]:
        asked, ours = sum(q["answers"] for q in i["questions"]), sum(q["pilgrim_answers"] for q in i["questions"])
        proof = i["basis"].capitalize() + (f", posts: {i['consumer_posts']}" if i["consumer_posts"] is not None else "")
        gap = f"Pilgrim in {ours} of {asked} answers" if asked else "Not measured"
        lines.append(f"| {i['concern']} | {proof} | {gap} | {i['business_action']} | {i['content_action']} | {i['kpi']} |")
    lines += ["", "## Content priorities", "", "70% visibility gap, 30% related consumer posts. Every question is a hair care buying question.", "",
              "| Buyer question | Priority | Name Pilgrim | Most named competitor | Related posts |", "|---|---|---|---|---|"]
    lines += [f"| {q['question_text']} | {q['content_priority']} | {q['pilgrim_answers']} of {q['answers']} | "
              f"{q['top_competitor'] or 'None'}, {q['top_competitor_answers']} of {q['answers']} | {q['related_posts']} |"
              for q in data["opportunities"][:10]]
    lines.append("")
    for number, i in enumerate(data["items"], 1):
        lines += [f"## {number}. {i['concern']}", "",
                  f"**{i['basis'].capitalize()}** · {i['confidence']} confidence · {i['priority']} priority · {i['team']}", "", "**Evidence**", ""]
        if i["consumer_posts"] is not None:
            lines.append(f"- Collected consumer posts that match this theme: {i['consumer_posts']}.")
        lines += [f"- {EVIDENCE[e['type']]}: {e['text']}" + (f" [Source]({e['url']})" if e["url"] else "") for e in i["evidence"]]
        if i["questions"]:
            lines += ["", "| Buyer question | Answers | Name Pilgrim | Most named competitor |", "|---|---|---|---|"]
            lines += [f"| {q['question_text']} | {q['answers']} | {q['pilgrim_answers']} | "
                      f"{q['top_competitor'] + ' (' + str(q['top_competitor_answers']) + ')' if q['top_competitor'] else 'None'} |"
                      for q in i["questions"]]
        lines += ["", f"**Possible explanation:** {i['explanation']}", "", f"**Business action:** {i['business_action']}", "",
                  f"**Content action:** {i['content_action']}", "", f"**How to measure it:** {i['kpi']}", ""]
    return "\n".join(lines)
