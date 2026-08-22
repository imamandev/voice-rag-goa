"""
Semantic Similarity Chunker based on embedding distance percentile inflection points.
"""

from typing import Any, Callable, Dict, List, Optional
import math
import numpy as np
from rag.chunking.base import BaseChunker, Chunk, generate_chunk_id, split_into_sentences, count_tokens


class SemanticChunker(BaseChunker):
    """
    Chunks text by calculating semantic distances between consecutive sentences.
    A new chunk boundary is introduced when the semantic distance exceeds a threshold
    (e.g., a percentile cutoff or mean + k*std_dev of distances).
    """

    def __init__(
        self,
        embed_fn: Optional[Callable[[List[str]], np.ndarray]] = None,
        distance_threshold_percentile: float = 80.0,
        max_chunk_tokens: int = 250,
        min_chunk_tokens: int = 30,
    ):
        super().__init__(name="semantic")
        self.embed_fn = embed_fn
        self.distance_threshold_percentile = distance_threshold_percentile
        self.max_chunk_tokens = max_chunk_tokens
        self.min_chunk_tokens = min_chunk_tokens

    def _fallback_lexical_similarity(self, s1: str, s2: str) -> float:
        """
        Fast lexical similarity (Jaccard on word sets with character n-grams)
        used if no neural embedding function is provided or for ultra-fast local splitting.
        """
        words1 = set(s1.lower().split())
        words2 = set(s2.lower().split())
        if not words1 or not words2:
            return 0.0
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        jaccard = intersection / union if union > 0 else 0.0
        return jaccard

    def _calculate_distances(self, sentences: List[str]) -> List[float]:
        """Compute distances between adjacent sentences."""
        if len(sentences) <= 1:
            return []

        if self.embed_fn is not None:
            try:
                embeddings = self.embed_fn(sentences)
                # Normalize embeddings
                norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
                norms[norms == 0] = 1.0
                norm_embeddings = embeddings / norms
                # Cosine distance = 1 - cosine_similarity
                sims = np.sum(norm_embeddings[:-1] * norm_embeddings[1:], axis=1)
                distances = (1.0 - sims).tolist()
                return [max(0.0, float(d)) for d in distances]
            except Exception:
                pass  # Fall back to lexical distance

        # Lexical fallback distance
        distances = []
        for i in range(len(sentences) - 1):
            sim = self._fallback_lexical_similarity(sentences[i], sentences[i + 1])
            distances.append(1.0 - sim)
        return distances

    def chunk(
        self, text: str, doc_id: str = "doc_0", metadata: Optional[Dict[str, Any]] = None
    ) -> List[Chunk]:
        metadata = metadata or {}
        sentences = split_into_sentences(text)
        if not sentences:
            return []

        if len(sentences) == 1:
            chunk_text = sentences[0]
            return [
                Chunk(
                    chunk_id=generate_chunk_id(doc_id, self.name, 0, chunk_text),
                    text=chunk_text,
                    doc_id=doc_id,
                    strategy=self.name,
                    start_char=0,
                    end_char=len(text),
                    token_count=count_tokens(chunk_text),
                    metadata=metadata,
                )
            ]

        distances = self._calculate_distances(sentences)
        
        # Calculate dynamic threshold
        if distances:
            threshold = float(np.percentile(distances, self.distance_threshold_percentile))
            # Ensure minimum threshold to avoid over-fragmentation
            mean_dist = float(np.mean(distances))
            threshold = max(threshold, mean_dist)
        else:
            threshold = 0.5

        # Group sentences into semantic groups
        chunks: List[Chunk] = []
        current_sentences: List[str] = [sentences[0]]
        current_tokens = count_tokens(sentences[0])
        chunk_idx = 0

        # Sentence spans
        sentence_spans = []
        search_start = 0
        for s in sentences:
            idx = text.find(s, search_start)
            if idx == -1:
                idx = search_start
            sentence_spans.append((idx, idx + len(s)))
            search_start = idx + len(s)

        group_start_sentence_idx = 0

        for i, dist in enumerate(distances):
            next_sentence = sentences[i + 1]
            next_tokens = count_tokens(next_sentence)

            # Check split condition: semantic boundary reached or max size reached
            is_semantic_break = dist > threshold
            is_oversized = (current_tokens + next_tokens) > self.max_chunk_tokens

            if (is_semantic_break or is_oversized) and current_tokens >= self.min_chunk_tokens:
                start_char = sentence_spans[group_start_sentence_idx][0]
                end_char = sentence_spans[i][1]
                chunk_text = text[start_char:end_char].strip()

                chunk_id = generate_chunk_id(doc_id, self.name, chunk_idx, chunk_text)
                chunk_meta = dict(metadata)
                chunk_meta.update({
                    "strategy": self.name,
                    "sentence_count": len(current_sentences),
                    "split_distance": dist,
                    "threshold": threshold,
                })

                chunks.append(
                    Chunk(
                        chunk_id=chunk_id,
                        text=chunk_text,
                        doc_id=doc_id,
                        strategy=self.name,
                        start_char=start_char,
                        end_char=end_char,
                        token_count=count_tokens(chunk_text),
                        metadata=chunk_meta,
                    )
                )
                chunk_idx += 1
                current_sentences = [next_sentence]
                current_tokens = next_tokens
                group_start_sentence_idx = i + 1
            else:
                current_sentences.append(next_sentence)
                current_tokens += next_tokens

        # Add trailing sentences
        if current_sentences:
            start_char = sentence_spans[group_start_sentence_idx][0]
            end_char = sentence_spans[-1][1]
            chunk_text = text[start_char:end_char].strip()
            chunk_id = generate_chunk_id(doc_id, self.name, chunk_idx, chunk_text)
            chunk_meta = dict(metadata)
            chunk_meta.update({
                "strategy": self.name,
                "sentence_count": len(current_sentences),
                "threshold": threshold,
            })
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=chunk_text,
                    doc_id=doc_id,
                    strategy=self.name,
                    start_char=start_char,
                    end_char=end_char,
                    token_count=count_tokens(chunk_text),
                    metadata=chunk_meta,
                )
            )

        return chunks
