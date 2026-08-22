"""
Universal Dataset & Document Loader with Multi-Strategy Indexing Pipeline and Adaptive Chunking.
Supports JSON (MSMARCO-XI, custom corpora), TXT, Markdown, CSV, and full directory ingestion.
"""

from typing import Any, Dict, List, Optional, Union
import json
import os
import glob
import csv
import re

from rag.chunking.base import Chunk, BaseChunker
from rag.chunking.sliding_window_chunker import SlidingWindowChunker
from rag.chunking.semantic_chunker import SemanticChunker
from rag.chunking.hierarchical_chunker import HierarchicalChunker
from rag.chunking.metadata_chunker import MetadataAwareChunker
from rag.chunking.adaptive_chunker import AdaptiveChunker
from rag.retrieval.vector_store import VectorStore


class UniversalDocumentLoader:
    """
    Universal file and directory loader capable of ingesting:
    - Structured JSON files (e.g. MSMARCO-XI, custom corpora)
    - Markdown (.md) documents
    - Plain text (.txt) documents
    - CSV / TSV files
    - Entire directories of mixed document types
    """

    def __init__(self, target_path: Optional[str] = None):
        if target_path is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            target_path = base_dir
        self.target_path = target_path

    def load_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Load documents from a specific file based on extension."""
        if not os.path.exists(file_path):
            return []

        ext = os.path.splitext(file_path)[1].lower()
        file_basename = os.path.basename(file_path)

        # 1. JSON files
        if ext == ".json":
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        docs = []
                        for idx, item in enumerate(data):
                            if isinstance(item, dict):
                                doc_id = item.get("doc_id", f"{file_basename}_{idx+1}")
                                text = item.get("text") or item.get("content") or item.get("body") or str(item)
                                docs.append({
                                    "doc_id": doc_id,
                                    "title": item.get("title", f"Document {idx+1}"),
                                    "topic": item.get("topic", "General"),
                                    "language": item.get("language", "en"),
                                    "source": item.get("source", file_basename),
                                    "text": text,
                                })
                        return docs
                    elif isinstance(data, dict):
                        text = data.get("text") or data.get("content") or json.dumps(data)
                        return [{
                            "doc_id": data.get("doc_id", file_basename),
                            "title": data.get("title", file_basename),
                            "topic": data.get("topic", "General"),
                            "language": data.get("language", "en"),
                            "source": file_basename,
                            "text": text,
                        }]
            except Exception as e:
                print(f"Error loading JSON file {file_path}: {e}")
                return []

        # 2. Markdown or Text files
        elif ext in [".txt", ".md", ".text"]:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    if not content.strip():
                        return []
                    
                    # Extract title from first heading or file name
                    title = file_basename
                    heading_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
                    if heading_match:
                        title = heading_match.group(1).strip()
                    
                    return [{
                        "doc_id": re.sub(r"[^\w\-]", "_", file_basename),
                        "title": title,
                        "topic": "Documentation" if ext == ".md" else "General Text",
                        "language": "hi" if re.search(r"[\u0900-\u097F]", content) else "en",
                        "source": file_basename,
                        "text": content,
                    }]
            except Exception as e:
                print(f"Error loading text file {file_path}: {e}")
                return []

        # 3. CSV files
        elif ext in [".csv", ".tsv"]:
            try:
                delimiter = "\t" if ext == ".tsv" else ","
                docs = []
                with open(file_path, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f, delimiter=delimiter)
                    for idx, row in enumerate(reader):
                        text_parts = [f"{k}: {v}" for k, v in row.items() if v]
                        text = "\n".join(text_parts)
                        doc_id = row.get("id") or row.get("doc_id") or f"{file_basename}_row_{idx+1}"
                        title = row.get("title") or row.get("name") or f"{file_basename} Row {idx+1}"
                        docs.append({
                            "doc_id": doc_id,
                            "title": title,
                            "topic": row.get("topic", "Structured Data"),
                            "language": "en",
                            "source": file_basename,
                            "text": text,
                        })
                return docs
            except Exception as e:
                print(f"Error loading CSV file {file_path}: {e}")
                return []

        return []

    def load_documents(self) -> List[Dict[str, Any]]:
        """Load all documents from target path (file or directory)."""
        if os.path.isfile(self.target_path):
            return self.load_file(self.target_path)
        
        elif os.path.isdir(self.target_path):
            all_docs = []
            for root, _, files in os.walk(self.target_path):
                for file in files:
                    if file.startswith(".") or file.startswith("__"):
                        continue
                    ext = os.path.splitext(file)[1].lower()
                    if ext in [".json", ".txt", ".md", ".csv", ".tsv"]:
                        full_path = os.path.join(root, file)
                        docs = self.load_file(full_path)
                        all_docs.extend(docs)
            return all_docs
        
        return []

    def process_and_index(
        self,
        vector_store: VectorStore,
        strategies: Optional[List[str]] = None,
        chunkers: Optional[Dict[str, BaseChunker]] = None,
    ) -> Dict[str, int]:
        """
        Chunk loaded documents using multiple strategies (including Adaptive Chunking)
        and index them into the vector database.
        """
        docs = self.load_documents()
        if not docs:
            return {"total_indexed": 0}

        if chunkers is None:
            chunkers = {
                "adaptive": AdaptiveChunker(),
                "hierarchical": HierarchicalChunker(),
                "semantic": SemanticChunker(),
                "metadata_aware": MetadataAwareChunker(),
                "sliding_window": SlidingWindowChunker(),
            }

        target_strategies = strategies or list(chunkers.keys())
        all_chunks: List[Chunk] = []
        counts_by_strategy: Dict[str, int] = {}

        for doc in docs:
            doc_id = doc.get("doc_id", "doc_unknown")
            text = doc.get("text", "")
            if not text.strip():
                continue

            meta = {
                "doc_id": doc_id,
                "title": doc.get("title", ""),
                "topic": doc.get("topic", ""),
                "language": doc.get("language", "en"),
                "source": doc.get("source", "UniversalLoader"),
            }

            for strat_name in target_strategies:
                if strat_name in chunkers:
                    chunker = chunkers[strat_name]
                    strategy_chunks = chunker.chunk(text, doc_id=doc_id, metadata=meta)
                    all_chunks.extend(strategy_chunks)
                    counts_by_strategy[strat_name] = counts_by_strategy.get(strat_name, 0) + len(strategy_chunks)

        vector_store.add_chunks(all_chunks)
        counts_by_strategy["total_indexed"] = len(all_chunks)
        counts_by_strategy["documents_processed"] = len(docs)
        return counts_by_strategy


class MSMARCODataLoader(UniversalDocumentLoader):
    """
    Backwards-compatible dataset loader for ai4bharat/MSMARCO-XI passages and benchmarks.
    """

    def __init__(self, data_path: Optional[str] = None):
        if data_path is None:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            data_path = os.path.join(base_dir, "sample_msmarco.json")
        super().__init__(target_path=data_path)
