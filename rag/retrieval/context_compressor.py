"""
Smart Context Compressor and Sentence Relevance Pruner.
Extracts query-relevant and topic-relevant sentences while discarding completely unrelated filler to preserve narrative coherence and token efficiency.
"""

from typing import Any, Dict, List, Optional, Tuple
import re
from rag.chunking.base import Chunk, count_tokens, split_into_sentences
from guardrails.domain_guard import STOPWORDS


class ContextCompressor:
    """
    Sentence-level relevance compressor for retrieved context chunks.
    Discards completely irrelevant context filler while preserving rich, in-depth topic detail.
    """

    def __init__(self, max_output_tokens: int = 1200, min_sentence_score: float = 0.05):
        self.max_output_tokens = max_output_tokens
        self.min_sentence_score = min_sentence_score

    def compress_chunks(
        self,
        query: str,
        retrieved_chunks: List[Tuple[Chunk, float]],
    ) -> Dict[str, Any]:
        """
        Assemble comprehensive, query-relevant context from top retrieved chunks.
        """
        if not retrieved_chunks:
            return {
                "compressed_text": "",
                "original_tokens": 0,
                "compressed_tokens": 0,
                "compression_ratio": 1.0,
                "selected_sentences": [],
                "pruned_sentences_count": 0,
            }

        q_lower = query.lower()
        q_terms = set(re.findall(r"\b[\w\u0900-\u097F\u0B80-\u0BFF\u0980-\u09FF]{3,}\b", q_lower))
        substantive_q = {w for w in q_terms if w not in STOPWORDS}
        if not substantive_q:
            substantive_q = q_terms

        # Combine top chunk texts
        chunk_texts = []
        for c, _ in retrieved_chunks[:3]:
            txt = c.parent_text if (c.strategy == "hierarchical" and c.parent_text) else c.text
            clean_t = re.sub(r"^\[.*?\]\n", "", txt).strip()
            if clean_t and clean_t not in chunk_texts:
                chunk_texts.append(clean_t)

        clean_text = "\n".join(chunk_texts)
        sentences = split_into_sentences(clean_text)
        if not sentences:
            sentences = [clean_text]

        scored_sentences = []
        for idx, s in enumerate(sentences):
            s_clean = s.strip()
            if not s_clean:
                continue
            s_terms = set(re.findall(r"\b[\w\u0900-\u097F\u0B80-\u0BFF\u0980-\u09FF]{3,}\b", s_clean.lower()))
            overlap = len(substantive_q & s_terms)
            
            # Boost based on question intent
            if "when" in q_lower or "date" in q_lower:
                if any(m in s_clean.lower() for m in ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "19", "20"]):
                    overlap += 2
            if "payload" in q_lower or "instrument" in q_lower:
                if any(inst in s_clean.lower() for inst in ["chaste", "ilsa", "rambha", "apxs", "libs"]):
                    overlap += 3

            scored_sentences.append((overlap, idx, s_clean))

        # Check which sentences have positive query overlap
        overlap_indices = [idx for overlap, idx, _ in scored_sentences if overlap > 0]

        if overlap_indices and len(overlap_indices) < len(sentences):
            selected_indices = set(overlap_indices)
            for idx in overlap_indices:
                if idx > 0:
                    selected_indices.add(idx - 1)
                if idx < len(sentences) - 1:
                    selected_indices.add(idx + 1)
            selected_sentences = [sentences[i] for i in sorted(selected_indices)]
        else:
            selected_sentences = [s for _, _, s in scored_sentences]

        compressed_text = " ".join(selected_sentences)
        orig_tokens = count_tokens(clean_text)
        comp_tokens = count_tokens(compressed_text)
        compression_ratio = comp_tokens / max(1, orig_tokens)

        return {
            "compressed_text": compressed_text,
            "original_tokens": orig_tokens,
            "compressed_tokens": comp_tokens,
            "compression_ratio": round(compression_ratio, 3),
            "selected_sentences": selected_sentences,
            "pruned_sentences_count": max(0, len(sentences) - len(selected_sentences)),
        }
