"""Finds tracked brands in AI answers using explicit, testable rules."""
import re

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


def find_brands(answer: str) -> list[str]:
    return [brand for brand, pattern in _COMPILED.items() if pattern.search(answer or "")]
