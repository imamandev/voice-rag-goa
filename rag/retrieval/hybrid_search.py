"""
Hybrid Dense + BM25 Retrieval Engine with Absolute Score Calibration.
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from rag.chunking.base import Chunk
from rag.retrieval.vector_store import VectorStore
from rag.retrieval.bm25 import BM25Index


class HybridSearcher:
    """
    Combines dense semantic vector similarity with sparse BM25 keyword matching
    using Reciprocal Rank Fusion (RRF) and Convex Linear Combination.
    """

    def __init__(
        self,
        vector_store: VectorStore,
        bm25_index: Optional[BM25Index] = None,
        default_alpha: float = 0.65,  # 0.65 Dense, 0.35 Sparse BM25
        rrf_k: int = 60,
    ):
        self.vector_store = vector_store
        self.bm25_index = bm25_index or BM25Index()
        self.default_alpha = default_alpha
        self.rrf_k = rrf_k
        self._sync_bm25()

    def _sync_bm25(self):
        """Ensure BM25 index is populated from the vector store chunks."""
        if self.vector_store.chunks and len(self.bm25_index.chunks) != len(self.vector_store.chunks):
            self.bm25_index.index_chunks(self.vector_store.chunks)

    def sync_index(self):
        """Explicitly re-index BM25 index from vector store chunks."""
        self._sync_bm25()

    def search_hybrid(
        self,
        query: str,
        top_k: int = 4,
        alpha: Optional[float] = None,
        strategy: Optional[str] = None,
        strategy_filter: Optional[str] = None,
        fusion_method: str = "linear",  # Default to calibrated linear combination
    ) -> List[Tuple[Chunk, float]]:
        """
        Execute hybrid search merging dense vector search and sparse BM25 search.
        Returns list of (Chunk, combined_score) sorted descending.
        """
        self._sync_bm25()
        target_strategy = strategy or strategy_filter
        alpha_val = self.default_alpha if alpha is None else alpha
        candidate_k = max(10, top_k * 3)

        # 1. Retrieve Dense Candidates
        dense_results = self.vector_store.search(
            query=query,
            top_k=candidate_k,
            strategy=target_strategy,
        )

        # 2. Retrieve Sparse BM25 Candidates
        bm25_results = self.bm25_index.search(
            query=query,
            top_k=candidate_k,
        )
        if strategy:
            bm25_results = [(c, s) for c, s in bm25_results if c.strategy == strategy]

        # 3. Calibrated Combination
        return self._convex_combination(dense_results, bm25_results, alpha_val, top_k)

    def _convex_combination(
        self,
        dense_results: List[Tuple[Chunk, float]],
        bm25_results: List[Tuple[Chunk, float]],
        alpha: float,
        top_k: int,
    ) -> List[Tuple[Chunk, float]]:
        """
        Calibrated combination of dense cosine similarity (0..1) and normalized BM25 score.
        Preserves true absolute similarity so domain guards can accurately identify off-topic queries.
        """
        chunk_map: Dict[str, Chunk] = {}
        dense_scores: Dict[str, float] = {}
        bm25_scores: Dict[str, float] = {}

        for chunk, score in dense_results:
            chunk_map[chunk.chunk_id] = chunk
            dense_scores[chunk.chunk_id] = max(0.0, float(score))

        for chunk, score in bm25_results:
            chunk_map[chunk.chunk_id] = chunk
            bm25_scores[chunk.chunk_id] = max(0.0, float(score))

        # Normalize BM25 scores relative to max
        if bm25_scores:
            max_bm25 = max(bm25_scores.values())
            if max_bm25 > 0:
                bm25_scores = {k: min(1.0, v / max_bm25) for k, v in bm25_scores.items()}

        combined: Dict[str, float] = {}
        all_cids = set(dense_scores.keys()) | set(bm25_scores.keys())

        for cid in all_cids:
            d_val = dense_scores.get(cid, 0.0)
            b_val = bm25_scores.get(cid, 0.0)
            # If query had strong keyword match in BM25, give bonus; otherwise retain dense score
            combined[cid] = (alpha * d_val) + ((1.0 - alpha) * b_val)

        sorted_cids = sorted(combined.items(), key=lambda x: -x[1])[:top_k]
        
        results = []
        for cid, score in sorted_cids:
            chunk = chunk_map[cid]
            chunk.score = round(score, 4)
            results.append((chunk, chunk.score))
            
        return results
