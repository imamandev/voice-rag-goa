"""
Sliding Window Chunker with Sentence Boundary Preservation and Configurable Overlap.
"""

from typing import Any, Dict, List, Optional
from rag.chunking.base import BaseChunker, Chunk, generate_chunk_id, split_into_sentences, count_tokens


class SlidingWindowChunker(BaseChunker):
    """
    Chunks text by grouping sentences into sliding windows with a specified
    chunk size (in tokens) and overlap (in tokens or sentences), ensuring
    clean sentence boundaries are never cut mid-sentence.
    """

    def __init__(
        self,
        chunk_size_tokens: int = 150,
        overlap_tokens: int = 30,
        min_chunk_tokens: int = 20,
    ):
        super().__init__(name="sliding_window")
        self.chunk_size_tokens = chunk_size_tokens
        self.overlap_tokens = overlap_tokens
        self.min_chunk_tokens = min_chunk_tokens

    def chunk(
        self, text: str, doc_id: str = "doc_0", metadata: Optional[Dict[str, Any]] = None
    ) -> List[Chunk]:
        metadata = metadata or {}
        sentences = split_into_sentences(text)
        if not sentences:
            return []

        chunks: List[Chunk] = []
        current_sentences: List[str] = []
        current_tokens = 0
        char_offset = 0

        # Map each sentence to its start and end character in the original text
        sentence_spans = []
        search_start = 0
        for s in sentences:
            idx = text.find(s, search_start)
            if idx == -1:
                idx = search_start
            sentence_spans.append((idx, idx + len(s)))
            search_start = idx + len(s)

        i = 0
        chunk_idx = 0
        while i < len(sentences):
            current_sentences = []
            current_tokens = 0
            start_i = i
            start_char = sentence_spans[start_i][0]

            while i < len(sentences):
                s = sentences[i]
                s_tokens = count_tokens(s)

                if current_tokens + s_tokens > self.chunk_size_tokens and current_sentences:
                    break

                current_sentences.append(s)
                current_tokens += s_tokens
                i += 1

            end_char = sentence_spans[i - 1][1] if i > 0 else len(text)
            chunk_text = text[start_char:end_char].strip()

            if count_tokens(chunk_text) >= self.min_chunk_tokens or not chunks:
                chunk_id = generate_chunk_id(doc_id, self.name, chunk_idx, chunk_text)
                chunk_meta = dict(metadata)
                chunk_meta.update({
                    "strategy": self.name,
                    "sentence_count": len(current_sentences),
                    "chunk_size_tokens": self.chunk_size_tokens,
                    "overlap_tokens": self.overlap_tokens,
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

            # Determine next start sentence index by backtracking for overlap
            if i >= len(sentences):
                break

            overlap_accum = 0
            backtrack_count = 0
            for back_idx in range(i - 1, start_i, -1):
                overlap_accum += count_tokens(sentences[back_idx])
                if overlap_accum <= self.overlap_tokens:
                    backtrack_count += 1
                else:
                    break

            i = max(start_i + 1, i - backtrack_count)

        return chunks
