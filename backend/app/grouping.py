"""Groups similar questions with TF-IDF and hierarchical clustering.

No AI is involved, so the same input always gives the same groups. The label of a group is a
real question from it, never generated text.
"""
import math
import re
from dataclasses import dataclass
from datetime import datetime

import numpy as np
from rapidfuzz import fuzz
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

DISTANCE_THRESHOLD = 0.72
HALF_LIFE_DAYS = 180
SYNONYMS = (
    (r"\bhair[\s-]*(?:fall(?:ing)?(?: out)?|shedding|loss)\b|\b(?:los\w+|shedding)\s+(?:my\s+|your\s+)?hair\b|\bbald(?:ness|ing)?\b|\balopecia\b", " hairloss "),
    (r"\b(?:re)?grow(?:th|ing|s)?\b", " growth "),
    (r"\bthin(?:ning|ner)?\b", " thinning "),
)
# Words that appear in most posts and say nothing about what makes a question different.
FILLER = re.compile(r"\b(?:hairs?|improv\w*|increas\w*|help\w*|reduc\w*|stop\w*|prevent\w*|promot\w*|caus\w*|"
                    r"us(?:e|es|ed|ing)|does|good|really|actually)\b")
# Hypotheses to test against evidence, not findings.
THEMES = {
    "ingredient transparency": r"\b(?:ingredients?|sulphate|sulfate|paraben|silicone|chemicals?|side effects?|toxic)\b",
    "brand-origin confusion": r"\b(?:indian brand|made in|which country|korean brand|french brand|owned by)\b",
    "advertising credibility": r"\b(?:scam|fake|paid (?:review|promotion)|sponsored|misleading|false claim|really works?|actually works?)\b",
    "affordability": r"\b(?:price|expensive|cheap|afford\w*|budget|cost|worth (?:it|the money))\b",
    "inclusive haircare": r"\b(?:curly|coily|wavy|frizzy|grey|gray|postpartum|pregnan\w+|menopaus\w+|teen\w*)\b",
    "product dissatisfaction": r"\b(?:did(?:n't| not) work|no results?|waste of money|made it worse|increased my hair|refund|disappointed)\b",
}


@dataclass
class Group:
    question: str
    members: list[int]
    theme: str | None
    latest: datetime
    score: float


def normalise(text: str) -> str:
    text = text.lower()
    for pattern, replacement in SYNONYMS:
        text = re.sub(pattern, replacement, text)
    return FILLER.sub(" ", text)


def is_near_duplicate(a: str, b: str) -> bool:
    return fuzz.token_sort_ratio(a.lower(), b.lower()) >= 94


def score(dates: list[datetime], now: datetime) -> float:
    """A mention is worth 1 today. 80% of that halves every 180 days; 20% never fades, so
    long-running questions still rank by how often they are asked."""
    return round(sum(0.2 + 0.8 * math.pow(0.5, max((now - d).days, 0) / HALF_LIFE_DAYS) for d in dates), 4)


def detect_theme(texts: list[str]) -> str | None:
    counts = {t: sum(bool(re.search(p, x, re.I)) for x in texts) for t, p in THEMES.items()}
    best = max(counts, key=counts.get)
    return best if counts[best] else None


def group_questions(questions: list[str], dates: list[datetime], now: datetime) -> list[Group]:
    if not questions:
        return []
    matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True,
                             token_pattern=r"(?u)\b\w\w+\b").fit_transform(map(normalise, questions)).toarray()
    # Text made only of stop words has no vector; cosine distance needs one, so give it its own axis.
    empty = np.flatnonzero(~matrix.any(axis=1))
    if len(empty):
        extra = np.zeros((len(questions), len(empty)))
        extra[empty, range(len(empty))] = 1
        matrix = np.hstack([matrix, extra])
    if len(questions) == 1:
        labels = np.zeros(1, dtype=int)
    else:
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
        member_dates = [dates[i] for i in members]
        groups.append(Group(question=questions[members[int(closeness.argmax())]], members=members,
                            theme=detect_theme([questions[i] for i in members]),
                            latest=max(member_dates), score=score(member_dates, now)))
    return sorted(groups, key=lambda g: (-g.score, -len(g.members), g.question))
