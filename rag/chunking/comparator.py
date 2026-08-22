"""
Chunking Strategy Comparator and Benchmarking Tool.
Compares semantic, hierarchical, metadata-aware, and sliding window chunkers
on chunk count, size variance, processing latency, and contextual boundary cohesion.
"""

from typing import Any, Dict, List, Optional
import time
import numpy as np
from rag.chunking.base import BaseChunker, Chunk, count_tokens
from rag.chunking.sliding_window_chunker import SlidingWindowChunker
from rag.chunking.semantic_chunker import SemanticChunker
from rag.chunking.hierarchical_chunker import HierarchicalChunker
from rag.chunking.metadata_chunker import MetadataAwareChunker


class ChunkingComparator:
    """
    Benchmarking and comparison harness for multi-strategy chunking pipelines.
    """

    def __init__(self, chunkers: Optional[Dict[str, BaseChunker]] = None):
        self.chunkers = chunkers or {
            "sliding_window": SlidingWindowChunker(),
            "semantic": SemanticChunker(),
            "hierarchical": HierarchicalChunker(),
            "metadata_aware": MetadataAwareChunker(),
        }

    def compare_document(
        self, text: str, doc_id: str = "benchmark_doc", metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Run all chunkers on a document and return comparative analytics."""
        results = {}
        metadata = metadata or {"title": "Benchmark Sample", "topic": "General", "language": "en"}

        for name, chunker in self.chunkers.items():
            t0 = time.perf_counter()
            chunks: List[Chunk] = chunker.chunk(text, doc_id=doc_id, metadata=metadata)
            duration_ms = (time.perf_counter() - t0) * 1000.0

            token_counts = [c.token_count for c in chunks] if chunks else [0]

            results[name] = {
                "strategy": name,
                "chunk_count": len(chunks),
                "duration_ms": round(duration_ms, 3),
                "total_tokens": sum(token_counts),
                "avg_tokens_per_chunk": round(float(np.mean(token_counts)), 1),
                "min_tokens": int(np.min(token_counts)),
                "max_tokens": int(np.max(token_counts)),
                "std_tokens": round(float(np.std(token_counts)), 1),
                "sample_chunks": [c.to_dict() for c in chunks[:3]],
            }

        return {
            "input_char_length": len(text),
            "input_est_tokens": count_tokens(text),
            "strategies": results,
        }
