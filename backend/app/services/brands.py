"""Finds tracked brands in AI answers using explicit, testable rules."""
import re
from dataclasses import dataclass

# "Plum", "WOW" and "Pilgrim" are ordinary words, so those need brand-like context.
PATTERNS = {
    "Pilgrim": r"\b(?:Pilgrim|PILGRIM)(?:'s|’s)?\b(?!\s+(?:Fathers?|[Ss]ites?|[Tt]rails?))|discoverpilgrim",
    "Minimalist": r"\b(?:Be\s?)?Minimalist\b(?!\s+(?:routine|approach|lifestyle|regimen|design|hair ?care routine))|beminimalist",
    "Mamaearth": r"(?i:\bmama\s?earth\b)",
    "The Derma Co": r"(?i:\b(?:the\s+)?derma\s?co\b\.?)|(?i:thedermaco)",
    "Plum": r"\bPlum\b(?!\s+(?:oil|extract|seed|juice|fruit|kernel))|plumgoodness",
    "WOW Skin Science": r"(?i:\bwow\s+(?:skin|life)\s+science\b)|\bWOW\b(?=\s+(?:[A-Z]|shampoo|hair|onion))|buywow",
}
BRANDS = tuple(PATTERNS)
_COMPILED = {brand: re.compile(pattern) for brand, pattern in PATTERNS.items()}
_PRAISE = re.compile(r"\b(?:recommend\w*|best|top|ideal|great|excellent|good|try|opt for|go for|consider|worth|popular)\b", re.I)
_CRITICISM = re.compile(r"\b(?:avoid|skip|not|n't|never|poor|worst|weak|overpriced|disappoint\w*)\b|n't\b", re.I)


@dataclass
class Mention:
    brand: str
    mentioned: bool
    recommended: bool
    context: str | None


def analyse(answer: str) -> list[Mention]:
    """One result per tracked brand, including the absent ones.

    `recommended` is a cautious keyword rule: a sentence naming the brand has praise and no criticism.
    """
    sentences = [s.strip() for s in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z*])", answer) if s.strip()]
    results = []
    for brand, pattern in _COMPILED.items():
        hits = [s for s in sentences if pattern.search(s)]
        if not hits and (match := pattern.search(answer)):  # the name itself was split across sentences
            hits = [answer[max(match.start() - 100, 0):match.end() + 100].strip()]
        praised = [s for s in hits if _PRAISE.search(s) and not _CRITICISM.search(s)]
        results.append(Mention(brand, bool(hits), bool(praised), (praised or hits)[0][:300] if hits else None))
    return results
