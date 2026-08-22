"""
Ultra-Low Latency Semantic Cache for RAG Queries (<2ms lookup).
"""

from typing import Any, Dict, List, Optional, Tuple
import time
import re
import numpy as np
from rag.retrieval.embeddings import EmbeddingEngine


class SemanticCache:
    """
    Semantic response cache storing queries, embeddings, and generated answers.
    Enables sub-2ms instant response for semantically identical or near-duplicate queries.
    """

    def __init__(
        self,
        embedding_engine: Optional[EmbeddingEngine] = None,
        similarity_threshold: float = 0.96,
        max_entries: int = 500,
    ):
        self.embedding_engine = embedding_engine or EmbeddingEngine()
        self.similarity_threshold = similarity_threshold
        self.max_entries = max_entries
        self.entries: List[Dict[str, Any]] = []
        self.embeddings: Optional[np.ndarray] = None

    def _extract_keywords(self, text: str) -> set:
        stopwords = {
            "what", "is", "the", "in", "of", "how", "many", "are", "tell", "me", "about",
            "which", "where", "when", "was", "did", "to", "for", "and", "a", "an", "does"
        }
        tokens = set(re.findall(r"\b[\w\u0900-\u097F\u0B80-\u0BFF\u0980-\u09FF]{2,}\b", text.lower()))
        return tokens - stopwords

    def get(self, query: str) -> Optional[Tuple[Dict[str, Any], float]]:
        """
        Check if query matches a cached entry semantically.
        Returns (cached_entry, similarity_score) if hit, else None.
        """
        if not self.entries or self.embeddings is None:
            return None

        q_emb = self.embedding_engine.embed_query(query)
        q_norm = np.linalg.norm(q_emb)
        if q_norm > 0:
            q_emb = q_emb / q_norm

        scores = np.dot(self.embeddings, q_emb)
        best_idx = int(np.argmax(scores))
        best_score = float(scores[best_idx])

        if best_score >= self.similarity_threshold:
            entry = dict(self.entries[best_idx])
            cached_q = entry.get("query", "")
            
            # Verify substantive keywords overlap to avoid cross-question collisions
            cached_kw = self._extract_keywords(cached_q)
            curr_kw = self._extract_keywords(query)
            if cached_kw and curr_kw:
                jaccard = len(cached_kw & curr_kw) / max(1, len(cached_kw | curr_kw))
                if jaccard < 0.60:
                    return None

            entry["cache_hit"] = True
            entry["similarity_score"] = best_score
            return entry, best_score

        return None

    def put(self, query: str, response: Dict[str, Any]):
        """Cache a query and its final RAG response."""
        q_emb = self.embedding_engine.embed_query(query)
        q_norm = np.linalg.norm(q_emb)
        if q_norm > 0:
            q_emb = q_emb / q_norm

        q_emb_2d = q_emb.reshape(1, -1)

        if len(self.entries) >= self.max_entries:
            # Evict oldest entry
            self.entries.pop(0)
            self.embeddings = self.embeddings[1:]

        entry = {
            "query": query,
            "response": response,
            "timestamp": time.time(),
        }
        self.entries.append(entry)

        if self.embeddings is None or len(self.embeddings) == 0:
            self.embeddings = q_emb_2d
        else:
            self.embeddings = np.vstack([self.embeddings, q_emb_2d])

    def clear(self):
        """Clear cache entries."""
        self.entries = []
        self.embeddings = None
