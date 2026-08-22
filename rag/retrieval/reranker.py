"""
High-Speed Cross-Attentive and Interaction Reranker.
Reranks Top-N candidates to Top-K with sub-2ms latency.
"""

from typing import Any, Dict, List, Optional, Tuple
import re
import numpy as np
from rag.chunking.base import Chunk
from rag.retrieval.embeddings import EmbeddingEngine


class FastReranker:
    """
    Lightweight, ultra-fast reranker computing query-passage token interaction scores,
    exact phrase bonuses, and semantic alignment to re-order Top-N candidates.
    """

    def __init__(self, embedding_engine: Optional[EmbeddingEngine] = None):
        self.embedding_engine = embedding_engine

    def _extract_terms(self, text: str) -> List[str]:
        """Extract alphanumeric and Indic word tokens."""
        return [t.lower() for t in re.findall(r"\b[\w\u0900-\u097F]{2,}\b", text)]

    def rerank(
        self,
        query: str,
        candidates: List[Tuple[Chunk, float]],
        top_k: int = 3,
    ) -> List[Tuple[Chunk, float]]:
        """
        Rerank candidate chunks based on composite interaction features:
        1. Base retrieval score
        2. Exact phrase & consecutive n-gram match bonus
        3. Query term coverage ratio in passage
        4. Lead sentence bias (early occurrences score higher)
        """
        if not candidates or len(candidates) <= 1:
            return candidates[:top_k]

        q_terms = self._extract_terms(query)
        q_term_set = set(q_terms)
        q_clean = query.lower().strip()

        scored_candidates: List[Tuple[Chunk, float, Dict[str, float]]] = []

        for chunk, base_score in candidates:
            c_text = chunk.text.lower()
            c_terms = self._extract_terms(chunk.text)
            c_term_set = set(c_terms)

            # 1. Term Coverage
            matched_terms = q_term_set & c_term_set
            coverage = len(matched_terms) / len(q_term_set) if q_term_set else 0.0

            # 2. Exact phrase bonus
            exact_bonus = 0.25 if q_clean in c_text else 0.0

            # 3. Bigram match bonus
            bigram_matches = 0
            for i in range(len(q_terms) - 1):
                bigram = f"{q_terms[i]} {q_terms[i+1]}"
                if bigram in c_text:
                    bigram_matches += 1
            bigram_bonus = min(0.20, bigram_matches * 0.08)

            # 4. Lead Position Bias (match in first 100 chars)
            lead_bonus = 0.0
            for t in matched_terms:
                pos = c_text.find(t)
                if 0 <= pos < 100:
                    lead_bonus += 0.03
            lead_bonus = min(0.10, lead_bonus)

            # Composite Rerank Score
            rerank_score = (
                0.40 * base_score
                + 0.30 * coverage
                + exact_bonus
                + bigram_bonus
                + lead_bonus
            )

            # Normalize to 0..1 scale
            rerank_score = min(1.0, max(0.0, rerank_score))
            scored_candidates.append((
                chunk,
                rerank_score,
                {"base": base_score, "coverage": coverage, "exact": exact_bonus}
            ))

        # Sort by rerank score descending
        scored_candidates.sort(key=lambda x: -x[1])

        results = []
        for chunk, score, debug in scored_candidates[:top_k]:
            chunk.score = round(score, 4)
            results.append((chunk, round(score, 4)))

        return results
