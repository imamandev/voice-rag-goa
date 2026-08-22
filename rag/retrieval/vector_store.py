"""
Ultra-Fast In-Memory Vector Store with Strategy Filtering and Sub-Millisecond Retrieval.
"""

from typing import Any, Dict, List, Optional, Tuple
import time
import numpy as np
from rag.chunking.base import Chunk
from rag.retrieval.embeddings import EmbeddingEngine


class VectorStore:
    """
    In-memory vector database optimized for sub-millisecond retrieval (<2ms)
    with multi-strategy chunk indexing and metadata filtering.
    """

    def __init__(self, embedding_engine: Optional[EmbeddingEngine] = None):
        self.embedding_engine = embedding_engine or EmbeddingEngine()
        self.chunks: List[Chunk] = []
        self.chunk_id_map: Dict[str, Chunk] = {}
        self.embeddings: Optional[np.ndarray] = None
        self.dimension: int = self.embedding_engine.dimension

    def add_chunks(self, chunks: List[Chunk], batch_size: int = 128) -> int:
        """Add chunks, compute embeddings, and update index."""
        if not chunks:
            return 0

        texts = [c.text for c in chunks]
        new_embeddings = self.embedding_engine.embed_texts(texts)

        # Normalize embeddings for cosine similarity
        norms = np.linalg.norm(new_embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        new_embeddings = new_embeddings / norms

        if self.embeddings is None or len(self.chunks) == 0:
            self.embeddings = new_embeddings
            self.chunks = list(chunks)
        else:
            self.embeddings = np.vstack([self.embeddings, new_embeddings])
            self.chunks.extend(chunks)

        for c in chunks:
            self.chunk_id_map[c.chunk_id] = c

        return len(chunks)

    def search(
        self,
        query: str,
        top_k: int = 4,
        strategy: Optional[str] = None,
        min_score: float = 0.0,
        metadata_filters: Optional[Dict[str, Any]] = None,
    ) -> List[Tuple[Chunk, float]]:
        """
        Execute sub-millisecond vector similarity search.
        Returns list of (Chunk, similarity_score) sorted by descending score.
        """
        if self.embeddings is None or len(self.chunks) == 0 or not query.strip():
            return []

        # 1. Embed query
        q_emb = self.embedding_engine.embed_query(query)
        q_norm = np.linalg.norm(q_emb)
        if q_norm > 0:
            q_emb = q_emb / q_norm

        # 2. Vectorized Cosine Similarity (Dot Product of normalized vectors)
        scores = np.dot(self.embeddings, q_emb)

        # 3. Filter indices based on strategy or metadata
        valid_indices = []
        for idx in range(len(self.chunks)):
            chunk = self.chunks[idx]
            if strategy and chunk.strategy != strategy:
                continue
            if metadata_filters:
                match = True
                for k, v in metadata_filters.items():
                    if chunk.metadata.get(k) != v:
                        match = False
                        break
                if not match:
                    continue
            valid_indices.append(idx)

        if not valid_indices:
            return []

        valid_indices = np.array(valid_indices, dtype=np.int64)
        sub_scores = scores[valid_indices]

        # 4. Top-K partition / sort
        if len(sub_scores) <= top_k:
            sorted_order = np.argsort(-sub_scores)
        else:
            # Fast partial sort
            top_k_indices = np.argpartition(-sub_scores, top_k)[:top_k]
            sorted_order = top_k_indices[np.argsort(-sub_scores[top_k_indices])]

        results = []
        for rel_idx in sorted_order:
            score = float(sub_scores[rel_idx])
            if score < min_score:
                continue
            orig_idx = valid_indices[rel_idx]
            chunk = self.chunks[orig_idx]
            chunk.score = score
            results.append((chunk, score))

        return results

    def get_stats(self) -> Dict[str, Any]:
        """Return store summary stats."""
        strategies = {}
        for c in self.chunks:
            strategies[c.strategy] = strategies.get(c.strategy, 0) + 1
        return {
            "total_chunks": len(self.chunks),
            "dimension": self.dimension,
            "strategies_breakdown": strategies,
        }

    def clear(self):
        """Clear the store."""
        self.chunks = []
        self.chunk_id_map = {}
        self.embeddings = None
