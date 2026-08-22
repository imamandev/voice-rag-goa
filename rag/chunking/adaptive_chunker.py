"""
Adaptive Multi-Strategy Chunker.
Analyzes document structure, entropy, headers, and language to dynamically select the optimal chunking strategy.
"""

from typing import Any, Dict, List, Optional, Tuple
import re
from rag.chunking.base import BaseChunker, Chunk, count_tokens, split_into_sentences
from rag.chunking.sliding_window_chunker import SlidingWindowChunker
from rag.chunking.semantic_chunker import SemanticChunker
from rag.chunking.hierarchical_chunker import HierarchicalChunker
from rag.chunking.metadata_chunker import MetadataAwareChunker


class AdaptiveChunker(BaseChunker):
    """
    Intelligent chunking router that inspects document characteristics
    and automatically delegates to the best suited chunking pipeline.
    """

    def __init__(
        self,
        hierarchical_chunker: Optional[HierarchicalChunker] = None,
        semantic_chunker: Optional[SemanticChunker] = None,
        metadata_chunker: Optional[MetadataAwareChunker] = None,
        sliding_window_chunker: Optional[SlidingWindowChunker] = None,
    ):
        super().__init__(name="adaptive")
        self.hierarchical = hierarchical_chunker or HierarchicalChunker()
        self.semantic = semantic_chunker or SemanticChunker()
        self.metadata_aware = metadata_chunker or MetadataAwareChunker()
        self.sliding_window = sliding_window_chunker or SlidingWindowChunker()

    def analyze_document(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> Tuple[str, Dict[str, Any]]:
        """
        Analyze document characteristics and decide optimal strategy.
        Returns (chosen_strategy_name, analysis_report).
        """
        metadata = metadata or {}
        char_len = len(text)
        sentences = split_into_sentences(text)
        sentence_count = len(sentences)
        est_tokens = count_tokens(text)

        # Check for rich structured metadata or header markers
        has_rich_metadata = bool(metadata.get("title") or metadata.get("topic") or metadata.get("source"))
        has_headers = bool(re.search(r"(?:^|\n)(?:#+\s|[A-Z0-9\s]{3,}:|\[.*?\])", text))

        # Check for bullet / list density
        list_items = len(re.findall(r"(?:^|\n)\s*[-*•\d+\.]\s+", text))
        list_density = list_items / max(1, sentence_count)

        # Decision Logic:
        # 1. If document is long (>400 tokens) with multi-sentence structures -> Hierarchical (best for retrieval + LLM reasoning)
        if est_tokens > 350 and sentence_count >= 6:
            chosen = "hierarchical"
            reason = "Long expository document (>350 tokens); hierarchical parent-child maximizes retrieval recall and context depth."

        # 2. If document has explicit headers / structured metadata -> Metadata-Aware
        elif (has_rich_metadata or has_headers) and est_tokens >= 30:
            chosen = "metadata_aware"
            reason = "Document contains rich section headers or structural metadata; metadata-aware chunking preserves provenance."

        # 3. If document has multiple sentences with shifting topics -> Semantic
        elif sentence_count >= 4 and list_density < 0.3:
            chosen = "semantic"
            reason = "Multi-sentence narrative with topic shifts; semantic distance chunking preserves coherent conceptual boundaries."

        # 4. Short or uniform text -> Sliding Window
        else:
            chosen = "sliding_window"
            reason = "Compact or uniform document; sliding window with boundary preservation ensures consistent chunk sizes."

        analysis = {
            "chosen_strategy": chosen,
            "reason": reason,
            "char_len": char_len,
            "est_tokens": est_tokens,
            "sentence_count": sentence_count,
            "has_headers": has_headers,
            "list_density": round(list_density, 2),
        }
        return chosen, analysis

    def chunk(
        self, text: str, doc_id: str = "doc_0", metadata: Optional[Dict[str, Any]] = None
    ) -> List[Chunk]:
        metadata = metadata or {}
        chosen_strategy, analysis = self.analyze_document(text, metadata)

        # Merge analysis into metadata
        doc_meta = dict(metadata)
        doc_meta["adaptive_routing"] = analysis

        if chosen_strategy == "hierarchical":
            return self.hierarchical.chunk(text, doc_id=doc_id, metadata=doc_meta)
        elif chosen_strategy == "metadata_aware":
            return self.metadata_aware.chunk(text, doc_id=doc_id, metadata=doc_meta)
        elif chosen_strategy == "semantic":
            return self.semantic.chunk(text, doc_id=doc_id, metadata=doc_meta)
        else:
            return self.sliding_window.chunk(text, doc_id=doc_id, metadata=doc_meta)
