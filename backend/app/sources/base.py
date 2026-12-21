from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RawSignal:
    """A public question. Author names are deliberately never collected."""
    source: str
    external_id: str
    url: str
    question: str
    excerpt: str
    posted_at: datetime
