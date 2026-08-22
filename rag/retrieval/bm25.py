"""
In-Memory BM25 Okapi Sparse Retrieval Engine with Multilingual Tokenization.
"""

from typing import Any, Dict, List, Optional, Tuple
import math
import re
from rag.chunking.base import Chunk


class BM25Index:
    """
    High-performance in-memory BM25 Okapi index for lexical search across multilingual chunks.
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.chunks: List[Chunk] = []
        self.doc_len: List[int] = []
        self.avg_doc_len: float = 0.0
        self.doc_freqs: Dict[str, int] = {}
        self.inverted_index: Dict[str, List[Tuple[int, int]]] = {}  # term -> list of (doc_idx, term_freq)
        self.total_docs: int = 0

    def _tokenize(self, text: str) -> List[str]:
        """
        Multilingual tokenizer extracting alphanumeric, Hindi/Indic script words, and acronyms.
        """
        if not text:
            return []
        # Support Latin and Unicode Indic scripts (Devanagari \u0900-\u097F, etc.)
        tokens = re.findall(r"\b[\w\u0900-\u097F]{2,}\b", text.lower())
        return tokens

    def index_chunks(self, chunks: List[Chunk]):
        """Build the inverted index over a list of chunks."""
        self.chunks = list(chunks)
        self.total_docs = len(chunks)
        self.doc_len = []
        self.doc_freqs = {}
        self.inverted_index = {}

        if self.total_docs == 0:
            self.avg_doc_len = 0.0
            return

        total_tokens = 0
        for doc_idx, chunk in enumerate(chunks):
            tokens = self._tokenize(chunk.text)
            d_len = len(tokens)
            self.doc_len.append(d_len)
            total_tokens += d_len

            # Count term frequencies in this document
            tf_map: Dict[str, int] = {}
            for t in tokens:
                tf_map[t] = tf_map.get(t, 0) + 1

            for term, freq in tf_map.items():
                if term not in self.inverted_index:
                    self.inverted_index[term] = []
                self.inverted_index[term].append((doc_idx, freq))
                self.doc_freqs[term] = self.doc_freqs.get(term, 0) + 1

        self.avg_doc_len = total_tokens / self.total_docs if self.total_docs > 0 else 0.0

    def search(self, query: str, top_k: int = 10) -> List[Tuple[Chunk, float]]:
        """
        Execute BM25 score calculation for query terms.
        Returns list of (Chunk, bm25_score) sorted descending.
        """
        if self.total_docs == 0 or not query.strip():
            return []

        q_tokens = self._tokenize(query)
        if not q_tokens:
            return []

        scores: Dict[int, float] = {}

        for term in q_tokens:
            if term not in self.inverted_index:
                continue

            df = self.doc_freqs.get(term, 0)
            # Standard Lucene/BM25 IDF formula
            idf = math.log(1.0 + (self.total_docs - df + 0.5) / (df + 0.5))
            if idf <= 0:
                idf = 0.001

            for doc_idx, tf in self.inverted_index[term]:
                doc_l = self.doc_len[doc_idx]
                denom = tf + self.k1 * (1.0 - self.b + self.b * (doc_l / self.avg_doc_len))
                term_score = idf * ((tf * (self.k1 + 1.0)) / denom)
                scores[doc_idx] = scores.get(doc_idx, 0.0) + term_score

        if not scores:
            return []

        # Sort by score descending
        sorted_docs = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
        return [(self.chunks[doc_idx], score) for doc_idx, score in sorted_docs]
