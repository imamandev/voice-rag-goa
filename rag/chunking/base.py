"""
Base classes and data models for document chunking strategies.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import hashlib
import re


@dataclass
class Chunk:
    """Represents a discrete chunk of text extracted from a source document."""
    chunk_id: str
    text: str
    doc_id: str
    strategy: str
    start_char: int = 0
    end_char: int = 0
    token_count: int = 0
    parent_id: Optional[str] = None
    parent_text: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    score: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "text": self.text,
            "doc_id": self.doc_id,
            "strategy": self.strategy,
            "start_char": self.start_char,
            "end_char": self.end_char,
            "token_count": self.token_count,
            "parent_id": self.parent_id,
            "parent_text": self.parent_text,
            "metadata": self.metadata,
            "score": self.score,
        }


def generate_chunk_id(doc_id: str, strategy: str, index: int, text: str) -> str:
    """Generate a deterministic unique ID for a chunk."""
    content_hash = hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
    return f"{doc_id}_{strategy}_{index}_{content_hash}"


def split_into_sentences(text: str) -> List[str]:
    """
    Split text into sentences cleanly, handling abbreviations, initials (e.g. Dr. B. R. Ambedkar), and Indic punctuation (।).
    """
    if not text:
        return []
    
    # Protect abbreviations and single capital initials like Dr., B., R., Mr.
    protected = text
    abbrevs = ["Dr.", "Mr.", "Mrs.", "Ms.", "Prof.", "B.", "R.", "vs.", "e.g.", "i.e.", "sq.", "km.", "No.", "Jan.", "Feb.", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
    for ab in abbrevs:
        protected = protected.replace(ab, ab.replace(".", "___DOT___"))
    
    # Protect single capital initials like A. B. C.
    protected = re.sub(r"\b([A-Z])\.", r"\1___DOT___", protected)
    
    splits = re.split(r"(?<=\.|\?|\!|।)\s+", protected)
    sentences = []
    for s in splits:
        s_clean = s.replace("___DOT___", ".").strip()
        if s_clean:
            sentences.append(s_clean)
            
    return sentences if sentences else [text.strip()]


def count_tokens(text: str) -> int:
    """Fast estimation of token count (~4 chars per token)."""
    return max(1, len(text) // 4)


class BaseChunker(ABC):
    """Abstract base class for all chunking strategies."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def chunk(self, text: str, doc_id: str = "doc_0", metadata: Optional[Dict[str, Any]] = None) -> List[Chunk]:
        """
        Split input text into chunks according to the strategy.
        """
        pass
