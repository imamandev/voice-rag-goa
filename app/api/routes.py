"""
FastAPI REST Routes for Voice RAG with 15-Feature Endpoints, Document Ingestion, and Evaluation Suite.
"""

from typing import Any, Dict, List, Optional
import os
import shutil
import tempfile
import time
from fastapi import APIRouter, File, Form, UploadFile, HTTPException
from pydantic import BaseModel

from rag.chunking.comparator import ChunkingComparator
from rag.retrieval.vector_store import VectorStore
from rag.retrieval.hybrid_search import HybridSearcher
from rag.retrieval.semantic_cache import SemanticCache
from data.data_loader import MSMARCODataLoader, UniversalDocumentLoader
from stt.factory import STTFactory
from guardrails.manager import GuardrailManager
from harness.orchestrator import RAGOrchestrator
from harness.schemas import VoiceRAGResponse
from analytics.benchmark_runner import BenchmarkRunner
from analytics.evaluation_suite import RetrievalEvaluationSuite
from app.config import config

router = APIRouter()

# Global state instances
_vector_store: Optional[VectorStore] = None
_hybrid_searcher: Optional[HybridSearcher] = None
_semantic_cache: Optional[SemanticCache] = None
_orchestrator: Optional[RAGOrchestrator] = None
_comparator: Optional[ChunkingComparator] = None
_eval_suite: Optional[RetrievalEvaluationSuite] = None
_data_loader: Optional[UniversalDocumentLoader] = None


def get_orchestrator() -> RAGOrchestrator:
    """Lazy initialize and return singleton RAG orchestrator."""
    global _vector_store, _hybrid_searcher, _semantic_cache, _orchestrator, _comparator, _eval_suite, _data_loader
    if _orchestrator is None:
        _vector_store = VectorStore()
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        data_dir = os.path.join(base_dir, "data")
        _data_loader = UniversalDocumentLoader(target_path=data_dir)
        _data_loader.process_and_index(_vector_store)
        
        _hybrid_searcher = HybridSearcher(vector_store=_vector_store)
        _semantic_cache = SemanticCache(embedding_engine=_vector_store.embedding_engine)
        guardrails = GuardrailManager()
        _orchestrator = RAGOrchestrator(
            vector_store=_vector_store,
            hybrid_searcher=_hybrid_searcher,
            semantic_cache=_semantic_cache,
            guardrails=guardrails,
        )
        _comparator = ChunkingComparator()
        _eval_suite = RetrievalEvaluationSuite(hybrid_searcher=_hybrid_searcher)
    return _orchestrator


class TextQueryRequest(BaseModel):
    query: str
    target_language: Optional[str] = "en"
    session_id: Optional[str] = None
    chunking_strategy: Optional[str] = "adaptive"
    hybrid_alpha: Optional[float] = None
    enable_reranking: bool = True
    enable_compression: bool = True
    enable_cache: bool = True
    enable_guardrails: bool = True
    top_k: int = 3
    stt_provider: Optional[str] = "sarvam"


class ChunkCompareRequest(BaseModel):
    text: str
    doc_id: Optional[str] = "custom_doc"


class GuardrailTestRequest(BaseModel):
    text: str


class CodeMixedTestRequest(BaseModel):
    text: str


class ContextCompressTestRequest(BaseModel):
    query: str
    text: str


class DirectoryIngestRequest(BaseModel):
    directory_path: Optional[str] = None
    strategies: Optional[List[str]] = None


@router.get("/languages")
async def handle_get_languages():
    """
    Return all supported multilingual synthesis languages.
    """
    from harness.multilingual_engine import SUPPORTED_LANGUAGES
    return {"supported_languages": SUPPORTED_LANGUAGES}


@router.post("/query", response_model=VoiceRAGResponse)
async def handle_query(
    query: Optional[str] = Form(None),
    audio_file: Optional[UploadFile] = File(None),
    target_language: Optional[str] = Form("en"),
    session_id: Optional[str] = Form(None),
    chunking_strategy: Optional[str] = Form("adaptive"),
    stt_provider: Optional[str] = Form("sarvam"),
    hybrid_alpha: Optional[float] = Form(None),
    enable_reranking: bool = Form(True),
    enable_compression: bool = Form(True),
    enable_cache: bool = Form(True),
    enable_guardrails: bool = Form(True),
    top_k: int = Form(3),
):
    """
    Execute Voice-to-Text or Direct Text RAG query with 15-feature pipeline and multilingual output.
    """
    orchestrator = get_orchestrator()
    audio_bytes = None

    if audio_file is not None:
        audio_bytes = await audio_file.read()

    stt_service = STTFactory.get_service(provider=stt_provider)

    response = await orchestrator.execute_voice_rag(
        audio_bytes=audio_bytes,
        query_text=query,
        stt_service=stt_service,
        chunking_strategy=chunking_strategy,
        top_k=top_k,
        hybrid_alpha=hybrid_alpha,
        enable_reranking=enable_reranking,
        enable_compression=enable_compression,
        enable_cache=enable_cache,
        enable_guardrails=enable_guardrails,
        target_language=target_language or "en",
        session_id=session_id,
    )
    return response


@router.post("/query-json", response_model=VoiceRAGResponse)
async def handle_json_query(req: TextQueryRequest):
    """
    Execute text-based RAG query via JSON payload with custom hybrid parameters and multilingual output.
    """
    orchestrator = get_orchestrator()
    response = await orchestrator.execute_voice_rag(
        query_text=req.query,
        chunking_strategy=req.chunking_strategy,
        top_k=req.top_k,
        hybrid_alpha=req.hybrid_alpha,
        enable_reranking=req.enable_reranking,
        enable_compression=req.enable_compression,
        enable_cache=req.enable_cache,
        enable_guardrails=req.enable_guardrails,
        target_language=req.target_language or "en",
        session_id=req.session_id,
    )
    return response


@router.get("/documents")
async def handle_get_documents():
    """
    Return all indexed documents and source files in the RAG knowledge base.
    """
    orch = get_orchestrator()
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_dir = os.path.join(base_dir, "data")
    
    files_info = []
    if os.path.exists(data_dir):
        for f in sorted(os.listdir(data_dir)):
            if f.startswith(".") or f.startswith("__"):
                continue
            fp = os.path.join(data_dir, f)
            if os.path.isfile(fp):
                files_info.append({
                    "filename": f,
                    "size_bytes": os.path.getsize(fp),
                    "extension": os.path.splitext(f)[1],
                })

    doc_ids = set()
    doc_titles = {}
    for c in orch.vector_store.chunks:
        doc_ids.add(c.doc_id)
        if c.doc_id not in doc_titles and c.metadata.get("title"):
            doc_titles[c.doc_id] = c.metadata.get("title")

    return {
        "total_documents": len(doc_ids),
        "total_chunks": len(orch.vector_store.chunks),
        "source_files": files_info,
        "document_catalog": [
            {"doc_id": did, "title": doc_titles.get(did, did)}
            for did in sorted(list(doc_ids))
        ],
        "vector_stats": orch.vector_store.get_stats(),
    }


@router.post("/documents/upload")
async def handle_upload_documents(files: List[UploadFile] = File(...)):
    """
    Upload and index custom documents (.json, .txt, .md, .csv) into the live RAG system.
    """
    orch = get_orchestrator()
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_dir = os.path.join(base_dir, "data")
    os.makedirs(data_dir, exist_ok=True)

    uploaded_files = []
    total_new_chunks = 0

    for file in files:
        safe_filename = os.path.basename(file.filename or "uploaded_file.txt")
        dest_path = os.path.join(data_dir, safe_filename)
        content = await file.read()
        with open(dest_path, "wb") as f:
            f.write(content)
        
        # Load and index
        loader = UniversalDocumentLoader(target_path=dest_path)
        stats = loader.process_and_index(orch.vector_store)
        uploaded_files.append({"filename": safe_filename, "indexed_chunks": stats.get("total_indexed", 0)})
        total_new_chunks += stats.get("total_indexed", 0)

    # Sync BM25 & Semantic Cache
    orch.hybrid_searcher.sync_index()
    orch.semantic_cache.clear()

    return {
        "status": "success",
        "uploaded_files": uploaded_files,
        "total_new_chunks": total_new_chunks,
        "total_store_chunks": len(orch.vector_store.chunks),
    }


@router.post("/documents/reindex")
async def handle_reindex_all(req: Optional[DirectoryIngestRequest] = None):
    """
    Reindex all documents from the data directory across all 5 chunking strategies.
    """
    orch = get_orchestrator()
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    target_dir = (req.directory_path if req and req.directory_path else None) or os.path.join(base_dir, "data")

    orch.vector_store.clear()
    orch.semantic_cache.clear()
    
    loader = UniversalDocumentLoader(target_path=target_dir)
    strategies = req.strategies if req else None
    counts = loader.process_and_index(orch.vector_store, strategies=strategies)
    orch.hybrid_searcher.sync_index()

    return {
        "status": "reindexed",
        "target_directory": target_dir,
        "breakdown": counts,
        "total_chunks": len(orch.vector_store.chunks),
    }


@router.post("/chunking-compare")
async def handle_chunking_compare(req: ChunkCompareRequest):
    """
    Compare all chunking strategies (including Adaptive Chunking) on input text.
    """
    get_orchestrator()
    global _comparator
    if _comparator is None:
        _comparator = ChunkingComparator()

    result = _comparator.compare_document(req.text, doc_id=req.doc_id or "compare_doc")
    return result


@router.get("/benchmark")
async def handle_run_benchmark(iterations: int = 2):
    """
    Run automated latency benchmarking suite across 92+ queries.
    """
    orchestrator = get_orchestrator()
    runner = BenchmarkRunner(orchestrator=orchestrator)
    report = await runner.run_benchmark(iterations=iterations)
    runner.save_reports(report)
    return report


@router.get("/evaluation-suite")
async def handle_run_eval_suite(top_k: int = 5, alpha: float = 0.65):
    """
    Execute Information Retrieval Evaluation Suite computing MRR@K, NDCG@K, Recall@K, Precision@K, and Hit Rate.
    """
    get_orchestrator()
    global _eval_suite
    if _eval_suite is None:
        _eval_suite = RetrievalEvaluationSuite(hybrid_searcher=_hybrid_searcher)
    
    return _eval_suite.evaluate_retrieval(top_k=top_k, alpha=alpha)


@router.post("/code-mixed/normalize")
async def handle_normalize_code_mixed(req: CodeMixedTestRequest):
    """
    Test Hinglish/Indic transliteration and code-mixed intent normalizer.
    """
    orch = get_orchestrator()
    return orch.code_mixed_processor.process(req.text)


@router.post("/guardrails/test")
async def handle_test_guardrail(req: GuardrailTestRequest):
    """
    Test input query directly against safety, domain, and confidence abstention guardrails.
    """
    orchestrator = get_orchestrator()
    safety_res = orchestrator.guardrails.check_input_safety(req.text)
    results = orchestrator.hybrid_searcher.search_hybrid(req.text, top_k=3)
    conf_res = orchestrator.guardrails.check_confidence_and_domain(req.text, results)

    return {
        "query": req.text,
        "safety": safety_res.to_dict(),
        "domain_and_abstention": conf_res.to_dict(),
        "retrieved_top_score": results[0][1] if results else 0.0,
    }


@router.get("/observability")
@router.get("/stats")
async def handle_observability_status():
    """
    Return circuit breaker health, failure counts, and cache telemetry.
    """
    orch = get_orchestrator()
    return {
        "circuit_breaker": {
            "name": orch.circuit_breaker.name,
            "state": orch.circuit_breaker.state,
            "failure_count": orch.circuit_breaker.failure_count,
            "can_execute": orch.circuit_breaker.can_execute(),
        },
        "semantic_cache": {
            "total_entries": len(orch.semantic_cache.entries),
            "similarity_threshold": orch.semantic_cache.similarity_threshold,
        },
        "vector_store": orch.vector_store.get_stats(),
        "bm25_index": {
            "total_documents": orch.hybrid_searcher.bm25_index.total_docs,
            "vocabulary_size": len(orch.hybrid_searcher.bm25_index.inverted_index),
        },
    }
