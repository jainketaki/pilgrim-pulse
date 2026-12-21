"""Cleaning text and deciding whether a post is about scalp hair fall or growth."""
import html
import re

HAIR_TOPIC = re.compile(
    r"\bhair[\s-]*(?:loss|fall(?:ing)?|growth|regrowth|thinning|shedding|break(?:age|ing))\b"
    r"|\b(?:los(?:e|ing)|thinning|shedding|grow(?:ing)?|regrow(?:ing)?)\s+(?:\w+\s+){0,2}hair\b"
    r"|\bhair\b.{0,30}\b(?:fall(?:s|ing)? out|grow(?:s|ing)?|thicker|thinner|thinning)\b"
    r"|\b(?:bald(?:ness|ing)?|alopecia|minoxidil|redensyl|receding hairline|hairline)\b", re.I)
OFF_TOPIC = re.compile(
    r"\b(?:pubic|beards?|facial hair|body hair|armpits?|legs?|chest hair|cochlear|hair[- ]cells?|"
    r"nose hair|ear hair|dogs?|cats?|animals?|reindeer|tarantulas?|horses?|mammals?|fur|grass|chemo\s?therapy|chemo|radiation|submarine|"
    r"eagles?|evolution\w*|eyebrows?|eyelash\w*|facial|face|mole|death|gr[ae]y|shiny|passport|in this style|grow long|the length|constant length|continuously|strange|masturbat\w*)\b", re.I)
QUESTION = re.compile(
    r"\?|^\s*(?:how|what|why|which|when|where|who|is|are|does|do|did|can|could|should|will|would|has|have)\b", re.I)


def clean(raw: str) -> str:
    text = re.sub(r"<(?:br|/p|/li)[^>]*>", " ", raw or "", flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return re.sub(r"\s+", " ", text).strip()


def is_relevant(text: str) -> bool:
    return bool(HAIR_TOPIC.search(text)) and not OFF_TOPIC.search(text)


def extract_question(text: str) -> str | None:
    """First sentence that reads as a question, in the person's own words."""
    for sentence in re.split(r"(?<=[?.!])\s+", clean(text)):
        if 3 <= len(sentence.split()) <= 45 and QUESTION.search(sentence):
            return sentence[:300]
    return None
