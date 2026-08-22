"""
Hierarchical (Parent-Child) Chunker.
Produces fine-grained child chunks for high-precision vector search
linked to broader parent context chunks for rich LLM generation.
"""

from typing import Any, Dict, List, Optional
from rag.chunking.base import BaseChunker, Chunk, generate_chunk_id, split_into_sentences, count_tokens


class HierarchicalChunker(BaseChunker):
    """
    Hierarchical / Parent-Child Chunking Strategy.
    - Parent Chunks: Large semantic blocks (~400-600 tokens) providing broad context.
    - Child Chunks: Smaller sub-segments (~80-150 tokens) indexed in vector search.
    Each child retains a reference to parent_id and parent_text.
    """

    def __init__(
        self,
        parent_chunk_size: int = 500,
        child_chunk_size: int = 120,
        child_overlap: int = 25,
    ):
        super().__init__(name="hierarchical")
        self.parent_chunk_size = parent_chunk_size
        self.child_chunk_size = child_chunk_size
        self.child_overlap = child_overlap

    def chunk(
        self, text: str, doc_id: str = "doc_0", metadata: Optional[Dict[str, Any]] = None
    ) -> List[Chunk]:
        metadata = metadata or {}
        sentences = split_into_sentences(text)
        if not sentences:
            return []

        # 1. Create Parent Chunks
        parent_groups: List[List[str]] = []
        curr_parent: List[str] = []
        curr_tokens = 0

        for s in sentences:
            s_tok = count_tokens(s)
            if curr_tokens + s_tok > self.parent_chunk_size and curr_parent:
                parent_groups.append(curr_parent)
                curr_parent = [s]
                curr_tokens = s_tok
            else:
                curr_parent.append(s)
                curr_tokens += s_tok

        if curr_parent:
            parent_groups.append(curr_parent)

        all_child_chunks: List[Chunk] = []

        # 2. For each Parent, generate Child Chunks
        for p_idx, p_sentences in enumerate(parent_groups):
            parent_text = " ".join(p_sentences)
            parent_id = f"{doc_id}_parent_{p_idx}"

            # Chunk the parent into smaller child chunks
            c_idx = 0
            curr_child_sentences: List[str] = []
            child_tokens = 0
            s_idx = 0

            while s_idx < len(p_sentences):
                s = p_sentences[s_idx]
                s_tok = count_tokens(s)

                if child_tokens + s_tok > self.child_chunk_size and curr_child_sentences:
                    child_text = " ".join(curr_child_sentences)
                    child_id = generate_chunk_id(doc_id, f"{self.name}_child", len(all_child_chunks), child_text)
                    
                    c_meta = dict(metadata)
                    c_meta.update({
                        "strategy": self.name,
                        "parent_id": parent_id,
                        "child_index": c_idx,
                        "parent_token_count": count_tokens(parent_text),
                    })

                    all_child_chunks.append(
                        Chunk(
                            chunk_id=child_id,
                            text=child_text,
                            doc_id=doc_id,
                            strategy=self.name,
                            token_count=count_tokens(child_text),
                            parent_id=parent_id,
                            parent_text=parent_text,
                            metadata=c_meta,
                        )
                    )
                    c_idx += 1
                    
                    # Backtrack for overlap
                    overlap_tokens_accum = 0
                    backtrack = 0
                    for b in range(len(curr_child_sentences) - 1, -1, -1):
                        overlap_tokens_accum += count_tokens(curr_child_sentences[b])
                        if overlap_tokens_accum <= self.child_overlap:
                            backtrack += 1
                        else:
                            break
                    
                    s_idx = max(s_idx - backtrack, s_idx)
                    curr_child_sentences = []
                    child_tokens = 0
                else:
                    curr_child_sentences.append(s)
                    child_tokens += s_tok
                    s_idx += 1

            if curr_child_sentences:
                child_text = " ".join(curr_child_sentences)
                child_id = generate_chunk_id(doc_id, f"{self.name}_child", len(all_child_chunks), child_text)
                c_meta = dict(metadata)
                c_meta.update({
                    "strategy": self.name,
                    "parent_id": parent_id,
                    "child_index": c_idx,
                    "parent_token_count": count_tokens(parent_text),
                })
                all_child_chunks.append(
                    Chunk(
                        chunk_id=child_id,
                        text=child_text,
                        doc_id=doc_id,
                        strategy=self.name,
                        token_count=count_tokens(child_text),
                        parent_id=parent_id,
                        parent_text=parent_text,
                        metadata=c_meta,
                    )
                )

        return all_child_chunks
