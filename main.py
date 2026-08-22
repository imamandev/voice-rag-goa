"""
Voice-Enabled RAG Application Entry Point.
HH Goa 2026 Shortlisting Task 2.
"""

from contextlib import asynccontextmanager
import os
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import config
from app.api.routes import router as api_router, get_orchestrator
from app.api.websockets import ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm up orchestrator, embeddings, and vector store on server start."""
    print("✨ [Voice-RAG] Initializing Knowledge Base & Vector Index from MSMARCO-XI...")
    orch = get_orchestrator()
    stats = orch.vector_store.get_stats()
    print(f"✅ [Voice-RAG] System ready! Indexed {stats['total_chunks']} chunks across {len(stats['strategies_breakdown'])} strategies.")
    yield
    print("🛑 [Voice-RAG] Server shutting down.")


app = FastAPI(
    title="Voice-Enabled RAG System (HH Goa 2026)",
    description="Sub-200ms Voice-to-Answer RAG pipeline with Sarvam AI/ElevenLabs STT, vast chunking, guardrails, and latency analytics.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(api_router, prefix="/api")
app.include_router(ws_router)

# Mount Static Files
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "static")
if not os.path.exists(static_dir):
    os.makedirs(static_dir, exist_ok=True)

app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def serve_index():
    """Serve main UI dashboard."""
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Voice-Enabled RAG API is active. Open /docs for API documentation."}


if __name__ == "__main__":
    port = int(os.getenv("PORT", config.PORT))
    host = os.getenv("HOST", config.HOST)
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=False,
    )
