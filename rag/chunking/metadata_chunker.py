"""
Metadata-Aware Document Chunker.
Preserves and embeds structured metadata (dataset source, language, topic, headers, query relations)
into chunk boundaries and retrieval representations.
"""

from typing import Any, Dict, List, Optional
from rag.chunking.base import BaseChunker, Chunk, generate_chunk_id, split_into_sentences, count_tokens


class MetadataAwareChunker(BaseChunker):
    """
    Metadata-Aware Chunker.
    Embeds document headers, language tags (Indic/English), and contextual keys
    directly into chunk payloads for metadata-guided vector retrieval and filtering.
    """

    def __init__(
        self,
        chunk_size_tokens: int = 160,
        include_header_prefix: bool = True,
    ):
        super().__init__(name="metadata_aware")
        self.chunk_size_tokens = chunk_size_tokens
        self.include_header_prefix = include_header_prefix

    def chunk(
        self, text: str, doc_id: str = "doc_0", metadata: Optional[Dict[str, Any]] = None
    ) -> List[Chunk]:
        metadata = metadata or {}
        sentences = split_into_sentences(text)
        if not sentences:
            return []

        # Extract metadata attributes
        lang = metadata.get("language", "en")
        title = metadata.get("title", "")
        topic = metadata.get("topic", "")
        source = metadata.get("source", "MSMARCO-XI")

        # Format header context
        header_parts = []
        if title:
            header_parts.append(f"Title: {title}")
        if topic:
            header_parts.append(f"Topic: {topic}")
        if lang:
            header_parts.append(f"Language: {lang}")
        header_parts.append(f"Source: {source}")
        
        header_prefix = f"[{' | '.join(header_parts)}]\n" if (self.include_header_prefix and header_parts) else ""
        header_tokens = count_tokens(header_prefix)

        effective_chunk_size = max(50, self.chunk_size_tokens - header_tokens)

        chunks: List[Chunk] = []
        curr_sentences: List[str] = []
        curr_tokens = 0
        chunk_idx = 0

        for s in sentences:
            s_tok = count_tokens(s)
            if curr_tokens + s_tok > effective_chunk_size and curr_sentences:
                body_text = " ".join(curr_sentences)
                full_text = f"{header_prefix}{body_text}" if self.include_header_prefix else body_text
                
                chunk_id = generate_chunk_id(doc_id, self.name, chunk_idx, full_text)
                c_meta = dict(metadata)
                c_meta.update({
                    "strategy": self.name,
                    "language": lang,
                    "title": title,
                    "topic": topic,
                    "source": source,
                    "has_header_prefix": self.include_header_prefix,
                })

                chunks.append(
                    Chunk(
                        chunk_id=chunk_id,
                        text=full_text,
                        doc_id=doc_id,
                        strategy=self.name,
                        token_count=count_tokens(full_text),
                        metadata=c_meta,
                    )
                )
                chunk_idx += 1
                curr_sentences = [s]
                curr_tokens = s_tok
            else:
                curr_sentences.append(s)
                curr_tokens += s_tok

        if curr_sentences:
            body_text = " ".join(curr_sentences)
            full_text = f"{header_prefix}{body_text}" if self.include_header_prefix else body_text
            chunk_id = generate_chunk_id(doc_id, self.name, chunk_idx, full_text)
            c_meta = dict(metadata)
            c_meta.update({
                "strategy": self.name,
                "language": lang,
                "title": title,
                "topic": topic,
                "source": source,
                "has_header_prefix": self.include_header_prefix,
            })
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=full_text,
                    doc_id=doc_id,
                    strategy=self.name,
                    token_count=count_tokens(full_text),
                    metadata=c_meta,
                )
            )

        return chunks
