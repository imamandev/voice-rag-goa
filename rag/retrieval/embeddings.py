"""
Fast Embedding Engine with Multilingual Support and Zero-Latency Fallback.
"""

from typing import List, Optional, Union
import hashlib
import time
import numpy as np


class EmbeddingEngine:
    """
    High-speed embedding inference engine.
    Supports sentence-transformers (e.g., all-MiniLM-L6-v2 or multilingual)
    with local in-memory caching and vectorized fallback.
    """

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        dimension: int = 384,
        device: str = "cpu",
        use_cache: bool = True,
    ):
        self.model_name = model_name
        self.dimension = dimension
        self.device = device
        self.use_cache = use_cache
        self._model = None
        self._cache = {}

    def _get_model(self):
        """Lazy load sentence-transformers model instantly from local cache."""
        if self._model is None:
            import os
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                    local_files_only=True,
                )
            except Exception:
                try:
                    from sentence_transformers import SentenceTransformer
                    self._model = SentenceTransformer(self.model_name, device=self.device)
                except Exception:
                    self._model = "fallback"
        return self._model

    def _fallback_embed(self, texts: List[str]) -> np.ndarray:
        """
        Deterministic, lightweight feature hashing projection
        for zero-latency offline / testing scenarios.
        """
        embeddings = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for i, text in enumerate(texts):
            words = text.lower().split()
            if not words:
                continue
            for word in words:
                h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
                idx = h % self.dimension
                val = 1.0 if (h % 2 == 0) else -1.0
                embeddings[i, idx] += val
            norm = np.linalg.norm(embeddings[i])
            if norm > 0:
                embeddings[i] /= norm
        return embeddings

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Embed a list of text strings into normalized vector embeddings."""
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        # Check cache
        uncached_indices = []
        uncached_texts = []
        result_embeddings = np.zeros((len(texts), self.dimension), dtype=np.float32)

        for i, text in enumerate(texts):
            if self.use_cache and text in self._cache:
                result_embeddings[i] = self._cache[text]
            else:
                uncached_indices.append(i)
                uncached_texts.append(text)

        if uncached_texts:
            model = self._get_model()
            if model != "fallback" and hasattr(model, "encode"):
                try:
                    new_embeddings = model.encode(
                        uncached_texts,
                        batch_size=64,
                        show_progress_bar=False,
                        normalize_embeddings=True,
                    )
                    new_embeddings = np.array(new_embeddings, dtype=np.float32)
                except Exception:
                    new_embeddings = self._fallback_embed(uncached_texts)
            else:
                new_embeddings = self._fallback_embed(uncached_texts)

            for idx, emb, text in zip(uncached_indices, new_embeddings, uncached_texts):
                result_embeddings[idx] = emb
                if self.use_cache and len(self._cache) < 10000:
                    self._cache[text] = emb

        return result_embeddings

    def embed_query(self, query: str) -> np.ndarray:
        """Embed a single query string."""
        return self.embed_texts([query])[0]
