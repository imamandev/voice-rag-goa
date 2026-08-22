"""
Application Configuration and Environment Settings.
"""

import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


class AppConfig:
    """Global configuration settings for the Voice RAG system."""

    # STT Provider Settings
    SARVAM_API_KEY: str = os.getenv("SARVAM_API_KEY", "")
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")
    DEFAULT_STT_PROVIDER: str = os.getenv("STT_PROVIDER", "sarvam")  # "sarvam" or "elevenlabs"

    # LLM Settings
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    DEFAULT_LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "fast_local")

    # Latency & Optimization Settings
    TARGET_LATENCY_MS: float = 200.0
    ENABLE_SEMANTIC_CACHE: bool = os.getenv("ENABLE_CACHE", "true").lower() == "true"
    CACHE_SIMILARITY_THRESHOLD: float = 0.94

    # Retrieval & Chunking Settings
    DEFAULT_CHUNKING_STRATEGY: str = os.getenv("CHUNKING_STRATEGY", "hierarchical")
    DEFAULT_TOP_K: int = 3
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

    # Guardrails Settings
    ENABLE_GUARDRAILS: bool = os.getenv("ENABLE_GUARDRAILS", "true").lower() == "true"
    MIN_DOMAIN_RELEVANCE_THRESHOLD: float = 0.30
    MIN_FAITHFULNESS_THRESHOLD: float = 0.35

    # Server Settings
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))


config = AppConfig()
