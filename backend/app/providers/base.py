from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class RawSignal:
    """A public question. Author names are deliberately never collected."""
    source: str
    external_id: str
    url: str
    question: str
    text: str
    published_at: datetime
    provenance: dict = field(default_factory=dict)  # how and where we got it
