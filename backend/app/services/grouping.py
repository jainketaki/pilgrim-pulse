"""Groups similar questions with TF-IDF and hierarchical clustering.

No AI is involved, so the same input always gives the same groups. The label of a group is a
real question from it, never generated text.
"""
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np
from rapidfuzz import fuzz
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

from ..database import Database

DISTANCE_THRESHOLD = 0.8
# Different words for one idea are replaced by one word, in this order.
SYNONYMS = (
    (r"\b(?:male[\s-]*pattern|androgen\w*|hereditary|inherit\w*|genetic\w*)\b", " inherited "),
    (r"\bhair[\s-]*(?:fall(?:ing)?(?: out)?|shedding|loss)\b|\b(?:los\w+|shedding)\s+(?:my\s+|your\s+)?hair\b|\bbald(?:ness|ing)?\b|\balopecia\b", " hairloss "),
    (r"\b(?:grow(?:ing)?|come|coming)\s+back\b|\b(?:how long to|restart)\s+(?:re)?grow(?:ing)?\b", " growback "),
    (r"\b(?:re)?grow(?:th|ing|s)?\b", " growth "),
    (r"\bthin(?:ning|ner)?\b", " thinning "),
    (r"\b(?:shav\w+|shave|trim\w*|cut(?:ting)?|wax\w*)\b", " haircut "),
    (r"\b(?:vitamins?|vitmain|biotin|b-complex|zinc|supplements?|protein|deficien\w+|diet\w*|foods?|yeast|silicea|methylsulfonylmethane)\b", " nutrition "),
    (r"\b(?:shampoos?|soap|wash\w*)\b", " washing "),
    (r"\btransplant\w*(?: an effective solution)?\b", " transplant "),
    (r"\b(?:hats?|helmets?|ponytails?)\b", " headwear "),
    (r"\b(?:men|male|women|female)\b", " gender "),
    (r"\b(?:infants?|bab(?:y|ies)|months old)\b", " infant "),
    (r"\b(?:solutions?|ways? (?:to|of)|treatments?)\b", " remedy "),
)
# Words that appear in most posts and say nothing about what makes a question different.
FILLER = re.compile(r"\b(?:hairs?|improv\w*|increas\w*|help\w*|reduc\w*|stop\w*|prevent\w*|promot\w*|caus\w*|"
                    r"us(?:e|es|ed|ing)|does|good|really|actually|faster|stronger|thicker|relat\w+|associat\w+|link\w*|"
                    r"ways?|natural\w*|treat|effective\w*|stud(?:y|ies)|prove\w*|people|make|"
                    r"delay\w*|revers\w*|best|works?|worked|needed|taking|tak(?:e|es)|human|eating|greater|chance|common|comparison|suffering|onset)\b")
# First match wins, so the most specific intents come first.
INTENTS = (
    ("safety", r"\b(?:safe|side effects?|harm\w*|damag\w*|toxic|risk\w*|pregnan\w+)\b"),
    ("product_choice", r"\b(?:best|which|recommend\w*|suggest\w*|brand|better|vs|versus|buy)\b"),
    ("cause", r"\b(?:why|caus\w+|reason|due to|induce|linked?)\b"),
    ("how_to", r"\b(?:how (?:to|do|can|should|long|often|much)|solution|routine|what should)\b"),
    ("effectiveness", r"\b(?:does|do|is|are|can|will|did|work\w*|effective\w*|improv\w+|increas\w+)\b"),
)


@dataclass
class Group:
    question: str
    members: list[int]


def normalise(text: str) -> str:
    text = text.lower()
    for pattern, replacement in SYNONYMS:
        text = re.sub(pattern, replacement, text)
    return FILLER.sub(" ", text)


def is_near_duplicate(a: str, b: str) -> bool:
    return fuzz.token_sort_ratio(a.lower(), b.lower()) >= 94


def detect_intent(question: str) -> str:
    return next((name for name, pattern in INTENTS if re.search(pattern, question, re.I)), "other")


def detect_category(questions: list[str]) -> str:
    growth = sum(bool(re.search(r"grow|thicker|longer", q, re.I)) for q in questions)
    return "hair_growth" if growth * 2 > len(questions) else "hair_fall"


def group_questions(questions: list[str]) -> list[Group]:
    if not questions:
        return []
    matrix = np.zeros((len(questions), 0))
    texts = [normalise(q) for q in questions]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    if any(vectorizer.build_analyzer()(t) for t in texts):
        matrix = vectorizer.fit_transform(texts).toarray()
    # A question with no distinctive words has no vector; cosine distance needs one, so give it its own axis.
    empty = np.flatnonzero(~matrix.any(axis=1))
    if len(empty):
        extra = np.zeros((len(questions), len(empty)))
        extra[empty, range(len(empty))] = 1
        matrix = np.hstack([matrix, extra])
    labels = np.zeros(1, dtype=int)
    if len(questions) > 1:
        labels = AgglomerativeClustering(n_clusters=None, distance_threshold=DISTANCE_THRESHOLD,
                                         metric="cosine", linkage="average").fit_predict(matrix)
    # Safety net: near-identical wording must never appear as two separate groups.
    for i in range(len(questions)):
        for j in range(i):
            if labels[i] != labels[j] and is_near_duplicate(questions[i], questions[j]):
                labels[labels == labels[i]] = labels[j]
    groups = []
    for label in sorted(set(labels)):
        members = [int(i) for i in np.flatnonzero(labels == label)]
        closeness = matrix[members] @ matrix[members].mean(axis=0)
        groups.append(Group(questions[members[int(closeness.argmax())]], members))
    return sorted(groups, key=lambda g: (-len(g.members), g.question))


def regroup(db: Database) -> int:
    """Rebuilds all groups in one transaction, so readers see the old groups or the new ones, never a mix.

    A new group takes the ID of the old group it shares the most posts with, which keeps IDs stable.
    """
    with db.transaction() as conn:
        rows = conn.execute("""SELECT s.id, s.question_text, gs.group_id FROM signals s
                               LEFT JOIN group_signals gs ON gs.signal_id = s.id ORDER BY s.id""").fetchall()
        groups = group_questions([r["question_text"] for r in rows])
        conn.execute("DELETE FROM group_signals")
        used, links = set(), []
        for group in groups:
            members = [rows[i] for i in group.members]
            previous = Counter(m["group_id"] for m in members if m["group_id"] and m["group_id"] not in used)
            values = (group.question, detect_intent(group.question), detect_category([m["question_text"] for m in members]))
            if previous:
                group_id = previous.most_common(1)[0][0]
                conn.execute("""UPDATE question_groups SET canonical_question=%s, intent=%s, category=%s, updated_at=now()
                                WHERE group_id=%s""", (*values, group_id))
            else:
                group_id = conn.execute("""INSERT INTO question_groups (canonical_question, intent, category)
                                           VALUES (%s,%s,%s) RETURNING group_id""", values).fetchone()["group_id"]
            used.add(group_id)
            links += [(group_id, m["id"]) for m in members]
        with conn.cursor() as cursor:
            cursor.executemany("INSERT INTO group_signals (group_id, signal_id) VALUES (%s,%s)", links)
        # Empty groups go, unless a content draft still refers to them.
        conn.execute("""DELETE FROM question_groups g WHERE NOT EXISTS (SELECT 1 FROM group_signals s WHERE s.group_id = g.group_id)
                        AND NOT EXISTS (SELECT 1 FROM content_drafts d WHERE d.question_group_id = g.group_id)""")
    return len(groups)
