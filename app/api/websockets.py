"""
WebSocket Handler for Live Real-Time Voice Streaming and Pipeline Telemetry.
"""

from typing import Optional
import json
import time
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.routes import get_orchestrator
from stt.factory import STTFactory

ws_router = APIRouter()


@ws_router.websocket("/ws/voice-rag")
async def voice_rag_websocket(websocket: WebSocket):
    """
    Bidirectional streaming WebSocket endpoint.
    Emits real-time progress events and telemetry throughout pipeline stages.
    """
    await websocket.accept()
    orchestrator = get_orchestrator()

    try:
        while True:
            # Receive either binary audio data or text/JSON message
            message = await websocket.receive()
            t0 = time.perf_counter()

            if "bytes" in message and message["bytes"]:
                audio_bytes = message["bytes"]
                
                # 1. Telemetry: STT Start
                await websocket.send_json({
                    "type": "stage_update",
                    "stage": "STT",
                    "status": "Transcribing audio with Sarvam AI...",
                    "timestamp": time.time(),
                })

                stt_service = STTFactory.get_service(provider="sarvam")
                stt_res = await stt_service.transcribe(audio_bytes)
                query_text = stt_res.text

                # 2. Telemetry: STT Complete
                await websocket.send_json({
                    "type": "stage_update",
                    "stage": "STT_COMPLETE",
                    "transcript": query_text,
                    "duration_ms": stt_res.duration_ms,
                    "provider": stt_res.provider,
                })

                # 3. Telemetry: Retrieval & Orchestration
                await websocket.send_json({
                    "type": "stage_update",
                    "stage": "RETRIEVAL",
                    "status": "Performing sub-millisecond vector search & guardrail evaluation...",
                })

                response = await orchestrator.execute_voice_rag(
                    query_text=query_text,
                    stt_service=stt_service,
                )

                # 4. Telemetry: Complete
                await websocket.send_json({
                    "type": "complete",
                    "response": response.model_dump(),
                    "total_ms": response.latency.total_end_to_end_ms,
                })

            elif "text" in message and message["text"]:
                try:
                    payload = json.loads(message["text"])
                    query_text = payload.get("query", "")
                    strategy = payload.get("chunking_strategy", "hierarchical")
                except Exception:
                    query_text = message["text"]
                    strategy = "hierarchical"

                # Telemetry: Start
                await websocket.send_json({
                    "type": "stage_update",
                    "stage": "QUERY_RECEIVED",
                    "query": query_text,
                })

                response = await orchestrator.execute_voice_rag(
                    query_text=query_text,
                    chunking_strategy=strategy,
                )

                await websocket.send_json({
                    "type": "complete",
                    "response": response.model_dump(),
                    "total_ms": response.latency.total_end_to_end_ms,
                })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
