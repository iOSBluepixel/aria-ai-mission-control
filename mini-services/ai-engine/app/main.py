"""
AI Mission Control Engine — Main FastAPI Application
=====================================================
Central FastAPI application that ties together all subsystems:

  - OllamaManager: Model lifecycle, inference, RAM management
  - SystemMonitor: Real-time hardware & model metrics
  - RAGEngine: ChromaDB-backed retrieval-augmented generation
  - AgentMemoryManager: Per-agent conversation memory with disk persistence
  - SwarmOrchestrator: Multi-agent orchestration (sequential/pipeline/collaborative)
  - OrchestrationEngine: Mission lifecycle, planning, Final Reveal

Exposes:
  - REST API for all operations
  - WebSocket endpoint for real-time events
  - SSE endpoints for streaming agent output
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import traceback
import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict, List, Optional, Set

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.config import AGENT_DEFINITIONS, MODEL_DEFINITIONS, ROLE_MODEL_MAP, config
from app.ollama_manager import OllamaManager
from app.agents.agent_system import SwarmOrchestrator
from app.rag.engine import RAGEngine
from app.memory.manager import AgentMemoryManager
from app.monitoring.system_monitor import SystemMonitor
from app.orchestration.engine import OrchestrationEngine

logger = logging.getLogger("ai-engine.main")

# ═══════════════════════════════════════════════════════════════════════════
# Global state — initialised during startup lifespan
# ═══════════════════════════════════════════════════════════════════════════

ollama_manager: Optional[OllamaManager] = None
system_monitor: Optional[SystemMonitor] = None
rag_engine: Optional[RAGEngine] = None
memory_manager: Optional[AgentMemoryManager] = None
swarm_orchestrator: Optional[SwarmOrchestrator] = None
orchestration_engine: Optional[OrchestrationEngine] = None

# Connected WebSocket clients
ws_clients: Set[WebSocket] = set()

# Background tasks
_metrics_broadcast_task: Optional[asyncio.Task] = None


# ═══════════════════════════════════════════════════════════════════════════
# WebSocket broadcast helper
# ═══════════════════════════════════════════════════════════════════════════


async def broadcast_event(event_type: str, data: Dict[str, Any]) -> None:
    """Fire-and-forget broadcast to every connected WebSocket client."""
    if not ws_clients:
        return
    message = json.dumps({"type": event_type, "data": data, "timestamp": time.time()})
    dead: List[WebSocket] = []
    for ws in ws_clients:
        try:
            await ws.send_text(message)
        except Exception:
            dead.append(ws)
    for ws in dead:
        ws_clients.discard(ws)


async def _activity_callback(event: Dict[str, Any]) -> None:
    """Bridge: subsystem activity callbacks → WebSocket broadcast."""
    event_type = event.get("type", "system:notification")
    # Map internal event types to WebSocket event names
    type_map = {
        "manager_started": "system:notification",
        "manager_stopped": "system:notification",
        "model_loading": "agent:status",
        "model_loaded": "agent:status",
        "model_unloaded": "agent:status",
        "inference_queued": "agent:status",
        "inference_started": "agent:status",
        "inference_completed": "agent:status",
        "mock_response": "agent:status",
        "thought": "agent:thought",
        "action": "agent:thought",
        "result": "agent:result",
        "system": "system:notification",
    }
    ws_type = type_map.get(event_type, "system:notification")
    await broadcast_event(ws_type, event)


# ═══════════════════════════════════════════════════════════════════════════
# Metrics broadcast loop (every 2s)
# ═══════════════════════════════════════════════════════════════════════════


async def _metrics_broadcast_loop() -> None:
    """Periodically broadcast system metrics to all WebSocket clients."""
    while True:
        try:
            await asyncio.sleep(2.0)
            if system_monitor and ws_clients:
                metrics = await system_monitor.get_system_metrics()
                await broadcast_event("metrics:update", metrics)
        except asyncio.CancelledError:
            return
        except Exception:
            logger.debug("Metrics broadcast error", exc_info=True)


# ═══════════════════════════════════════════════════════════════════════════
# Application lifespan — startup / shutdown
# ═══════════════════════════════════════════════════════════════════════════


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise all subsystems on startup; tear down on shutdown."""
    global ollama_manager, system_monitor, rag_engine, memory_manager
    global swarm_orchestrator, orchestration_engine, _metrics_broadcast_task

    logger.info("🚀 AI Mission Control Engine starting up…")

    # 1. OllamaManager — with health check (graceful if Ollama unavailable)
    try:
        ollama_manager = await OllamaManager.get_instance()
        await ollama_manager.start()
        logger.info("OllamaManager started — health=%s", ollama_manager.health.value)
    except Exception as exc:
        logger.warning("OllamaManager startup failed (will use mocks): %s", exc)
        ollama_manager = None

    # 2. SystemMonitor — start background monitoring
    try:
        system_monitor = SystemMonitor.get_instance()
        await system_monitor.start_monitoring(interval=2.0)
        logger.info("SystemMonitor started")
    except Exception as exc:
        logger.warning("SystemMonitor startup failed: %s", exc)
        system_monitor = None

    # 3. RAGEngine — initialize with pre-loaded knowledge
    try:
        import sys
        old_limit = sys.getrecursionlimit()
        sys.setrecursionlimit(5000)
        try:
            rag_engine = RAGEngine()
            rag_engine.initialize()
            logger.info("RAGEngine initialized — backend=%s", rag_engine.get_collection_stats().get("backend", "unknown"))
        finally:
            sys.setrecursionlimit(old_limit)
    except Exception as exc:
        logger.warning("RAGEngine startup failed: %s", exc)
        rag_engine = None

    # 4. AgentMemoryManager — load from disk
    try:
        memory_manager = await AgentMemoryManager.get_instance()
        logger.info("AgentMemoryManager loaded")
    except Exception as exc:
        logger.warning("AgentMemoryManager startup failed: %s", exc)
        memory_manager = None

    # 5. SwarmOrchestrator
    try:
        swarm_orchestrator = SwarmOrchestrator()
        logger.info("SwarmOrchestrator created")
    except Exception as exc:
        logger.warning("SwarmOrchestrator creation failed: %s", exc)
        swarm_orchestrator = None

    # 6. OrchestrationEngine
    try:
        orchestration_engine = OrchestrationEngine.get_instance()
        # Wire up event callbacks → WebSocket
        orchestration_engine.on_mission_start(_orchestration_event_bridge)
        orchestration_engine.on_mission_progress(_orchestration_event_bridge)
        orchestration_engine.on_mission_complete(_orchestration_event_bridge)
        orchestration_engine.on_agent_start(_orchestration_event_bridge)
        orchestration_engine.on_agent_complete(_orchestration_event_bridge)
        orchestration_engine.on_reveal_phase_change(_orchestration_event_bridge)
        logger.info("OrchestrationEngine initialized")
    except Exception as exc:
        logger.warning("OrchestrationEngine startup failed: %s", exc)
        orchestration_engine = None

    # Register activity callbacks for OllamaManager and AgentSystem
    try:
        from app.ollama_manager import register_activity_callback as ollama_register
        ollama_register(_activity_callback)
    except Exception:
        pass
    try:
        from app.agents.agent_system import register_activity_callback as agent_register
        agent_register(_activity_callback)
    except Exception:
        pass

    # Start metrics broadcast loop
    _metrics_broadcast_task = asyncio.create_task(_metrics_broadcast_loop())

    logger.info("✅ AI Mission Control Engine ready — all subsystems initialised")

    yield  # ── App is running ──

    # ── Shutdown ──────────────────────────────────────────────────────────
    logger.info("🛑 AI Mission Control Engine shutting down…")

    # Cancel metrics broadcast
    if _metrics_broadcast_task and not _metrics_broadcast_task.done():
        _metrics_broadcast_task.cancel()

    # Save memory
    if memory_manager:
        try:
            await memory_manager.save_to_disk()
            logger.info("Agent memory saved to disk")
        except Exception:
            logger.warning("Failed to save memory on shutdown", exc_info=True)

    # Stop monitoring
    if system_monitor:
        try:
            await system_monitor.stop_monitoring()
            logger.info("SystemMonitor stopped")
        except Exception:
            logger.warning("Failed to stop monitor", exc_info=True)

    # Stop OllamaManager
    if ollama_manager:
        try:
            await ollama_manager.stop()
            logger.info("OllamaManager stopped")
        except Exception:
            logger.warning("Failed to stop OllamaManager", exc_info=True)

    # Close any remaining WebSocket connections
    for ws in list(ws_clients):
        try:
            await ws.close()
        except Exception:
            pass
    ws_clients.clear()

    logger.info("✅ AI Mission Control Engine shut down cleanly")


async def _orchestration_event_bridge(data: Dict[str, Any]) -> None:
    """Bridge orchestration engine events to WebSocket broadcast."""
    # Map orchestration event types to WS event names
    event_type = data.get("type", "mission:update")
    type_map = {
        "mission_start": "mission:update",
        "mission_progress": "mission:update",
        "mission_complete": "mission:update",
        "agent_start": "agent:status",
        "agent_complete": "agent:status",
        "reveal_phase_change": "reveal:phase",
    }
    ws_type = type_map.get(event_type, "mission:update")
    await broadcast_event(ws_type, data)


# ═══════════════════════════════════════════════════════════════════════════
# FastAPI app
# ═══════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="AI Mission Control Engine",
    description="Multi-agent AI orchestration backend with local Ollama models",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow all origins for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ═══════════════════════════════════════════════════════════════════════════
# Global exception handler
# ═══════════════════════════════════════════════════════════════════════════


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error("Unhandled exception: %s\n%s", exc, traceback.format_exc())
    return {
        "error": str(exc),
        "detail": traceback.format_exc() if config.debug else "Internal server error",
        "status": "error",
    }


# ═══════════════════════════════════════════════════════════════════════════
# Request / Response models
# ═══════════════════════════════════════════════════════════════════════════


class ExecuteAgentRequest(BaseModel):
    role: str
    task: str
    context: Optional[str] = None


class LaunchSwarmRequest(BaseModel):
    mission: str
    mode: str = "sequential"
    agent_roles: Optional[List[str]] = None


class RAGSearchRequest(BaseModel):
    query: str
    max_results: Optional[int] = None


class RAGIngestRequest(BaseModel):
    documents: List[Dict[str, Any]]


class LoadModelRequest(BaseModel):
    model_name: str


class MissionStartRequest(BaseModel):
    description: str


class RevealStartRequest(BaseModel):
    problem: str


class DemoRoastRequest(BaseModel):
    name: str
    topic: str


class DemoTemperatureRequest(BaseModel):
    prompt: str
    temperatures: Optional[List[float]] = Field(default_factory=lambda: [0.3, 0.7, 1.0])


class DemoImageRequest(BaseModel):
    prompt: str


# ═══════════════════════════════════════════════════════════════════════════
# WebSocket endpoint
# ═══════════════════════════════════════════════════════════════════════════


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Main WebSocket endpoint for real-time communication."""
    await websocket.accept()
    ws_clients.add(websocket)

    # Send initial system status
    try:
        initial_status = await _get_full_status()
        await websocket.send_text(json.dumps({
            "type": "system:status",
            "data": initial_status,
            "timestamp": time.time(),
        }))
    except Exception:
        logger.debug("Failed to send initial status via WebSocket")

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "data": {"message": "Invalid JSON"},
                    "timestamp": time.time(),
                }))
                continue

            msg_type = msg.get("type", "")

            # ── Subscribe ───────────────────────────────────────────────
            if msg_type == "subscribe":
                await websocket.send_text(json.dumps({
                    "type": "system:notification",
                    "data": {"message": "Subscribed to all events"},
                    "timestamp": time.time(),
                }))

            # ── Execute single agent ────────────────────────────────────
            elif msg_type == "execute_agent":
                role = msg.get("role", "")
                task = msg.get("task", "")
                context = msg.get("context", "")
                if not role or not task:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": {"message": "Missing 'role' or 'task'"},
                        "timestamp": time.time(),
                    }))
                    continue
                # Run in background so we don't block the WS loop
                asyncio.create_task(
                    _ws_execute_agent(websocket, role, task, context)
                )

            # ── Launch swarm ────────────────────────────────────────────
            elif msg_type == "launch_swarm":
                mission = msg.get("mission", "")
                mode = msg.get("mode", "sequential")
                if not mission:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": {"message": "Missing 'mission'"},
                        "timestamp": time.time(),
                    }))
                    continue
                asyncio.create_task(
                    _ws_launch_swarm(websocket, mission, mode)
                )

            # ── Cancel swarm ────────────────────────────────────────────
            elif msg_type == "cancel_swarm":
                if swarm_orchestrator and swarm_orchestrator.is_running:
                    # Cancel via orchestration engine if available
                    await broadcast_event("swarm:progress", {
                        "status": "cancelled",
                        "message": "Swarm execution cancelled",
                    })
                await websocket.send_text(json.dumps({
                    "type": "system:notification",
                    "data": {"message": "Cancel requested"},
                    "timestamp": time.time(),
                }))

            # ── RAG search ──────────────────────────────────────────────
            elif msg_type == "rag_search":
                query = msg.get("query", "")
                if not query:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": {"message": "Missing 'query'"},
                        "timestamp": time.time(),
                    }))
                    continue
                if rag_engine:
                    result = rag_engine.search(query)
                    await websocket.send_text(json.dumps({
                        "type": "rag:results",
                        "data": result,
                        "timestamp": time.time(),
                    }))
                else:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": {"message": "RAG engine not available"},
                        "timestamp": time.time(),
                    }))

            # ── Start mission ───────────────────────────────────────────
            elif msg_type == "start_mission":
                description = msg.get("description", "")
                if not description:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": {"message": "Missing 'description'"},
                        "timestamp": time.time(),
                    }))
                    continue
                asyncio.create_task(
                    _ws_start_mission(websocket, description)
                )

            # ── Start reveal ────────────────────────────────────────────
            elif msg_type == "start_reveal":
                problem = msg.get("problem", "")
                if not problem:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": {"message": "Missing 'problem'"},
                        "timestamp": time.time(),
                    }))
                    continue
                asyncio.create_task(
                    _ws_start_reveal(websocket, problem)
                )

            # ── Advance reveal ──────────────────────────────────────────
            elif msg_type == "advance_reveal":
                if orchestration_engine:
                    result = await orchestration_engine.advance_reveal()
                    if result:
                        await broadcast_event("reveal:phase", result)
                    else:
                        await websocket.send_text(json.dumps({
                            "type": "system:notification",
                            "data": {"message": "No active reveal to advance"},
                            "timestamp": time.time(),
                        }))
                else:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "data": {"message": "Orchestration engine not available"},
                        "timestamp": time.time(),
                    }))

            # ── Ping (keepalive) ────────────────────────────────────────
            elif msg_type == "ping":
                await websocket.send_text(json.dumps({
                    "type": "pong",
                    "data": {"time": time.time()},
                    "timestamp": time.time(),
                }))

            else:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "data": {"message": f"Unknown command type: {msg_type}"},
                    "timestamp": time.time(),
                }))

    except WebSocketDisconnect:
        ws_clients.discard(websocket)
        logger.info("WebSocket client disconnected (total: %d)", len(ws_clients))
    except Exception as exc:
        ws_clients.discard(websocket)
        logger.warning("WebSocket error: %s", exc)


async def _ws_execute_agent(ws: WebSocket, role: str, task: str, context: str) -> None:
    """Execute a single agent and stream thoughts via WebSocket."""
    if not swarm_orchestrator:
        await ws.send_text(json.dumps({
            "type": "error",
            "data": {"message": "Swarm orchestrator not available"},
            "timestamp": time.time(),
        }))
        return

    try:
        await broadcast_event("agent:status", {
            "role": role,
            "status": "thinking",
            "message": f"Starting agent {role}…",
        })

        result = await swarm_orchestrator.execute_agent(
            role=role, task=task, context=context
        )

        await broadcast_event("agent:result", {
            "role": role,
            "status": "complete",
            "result": result[:2000] if result else "",
            "tokens": len(result.split()) if result else 0,
        })

        # Store in memory
        if memory_manager:
            agent_def = AGENT_DEFINITIONS.get(role, {})
            agent_id = agent_def.get("id", role)
            await memory_manager.add_turn(agent_id, "user", task)
            await memory_manager.add_turn(agent_id, "assistant", result or "")

    except Exception as exc:
        logger.error("WS execute_agent failed: %s", exc)
        await broadcast_event("agent:status", {
            "role": role,
            "status": "error",
            "error": str(exc),
        })


async def _ws_launch_swarm(ws: WebSocket, mission: str, mode: str) -> None:
    """Launch a swarm mission via WebSocket."""
    if not swarm_orchestrator:
        await ws.send_text(json.dumps({
            "type": "error",
            "data": {"message": "Swarm orchestrator not available"},
            "timestamp": time.time(),
        }))
        return

    try:
        await broadcast_event("swarm:progress", {
            "status": "starting",
            "mission": mission[:300],
            "mode": mode,
        })

        result = await swarm_orchestrator.launch_swarm(
            mission=mission, mode=mode
        )

        await broadcast_event("swarm:progress", {
            "status": "complete",
            "mission": mission[:300],
            "mode": mode,
        })

    except Exception as exc:
        logger.error("WS launch_swarm failed: %s", exc)
        await broadcast_event("swarm:progress", {
            "status": "error",
            "error": str(exc),
        })


async def _ws_start_mission(ws: WebSocket, description: str) -> None:
    """Start an orchestration mission via WebSocket."""
    if not orchestration_engine:
        await ws.send_text(json.dumps({
            "type": "error",
            "data": {"message": "Orchestration engine not available"},
            "timestamp": time.time(),
        }))
        return

    try:
        mission_id = await orchestration_engine.start_mission(description)
        await broadcast_event("mission:update", {
            "mission_id": mission_id,
            "status": "started",
            "description": description[:300],
        })
    except Exception as exc:
        logger.error("WS start_mission failed: %s", exc)
        await broadcast_event("mission:update", {
            "status": "error",
            "error": str(exc),
        })


async def _ws_start_reveal(ws: WebSocket, problem: str) -> None:
    """Start a reveal presentation via WebSocket."""
    if not orchestration_engine:
        await ws.send_text(json.dumps({
            "type": "error",
            "data": {"message": "Orchestration engine not available"},
            "timestamp": time.time(),
        }))
        return

    try:
        mission_id = await orchestration_engine.execute_reveal(problem)
        await broadcast_event("reveal:phase", {
            "mission_id": mission_id,
            "status": "started",
        })
    except Exception as exc:
        logger.error("WS start_reveal failed: %s", exc)
        await broadcast_event("reveal:phase", {
            "status": "error",
            "error": str(exc),
        })


# ═══════════════════════════════════════════════════════════════════════════
# Helper: full system status
# ═══════════════════════════════════════════════════════════════════════════


async def _get_full_status() -> Dict[str, Any]:
    """Return a comprehensive system status dict."""
    ollama_status = {}
    if ollama_manager:
        try:
            ollama_status = ollama_manager.get_status()
        except Exception:
            ollama_status = {"health": "error", "is_running": False}
    else:
        ollama_status = {"health": "unavailable", "is_running": False}

    monitor_status = {}
    if system_monitor:
        try:
            monitor_status = await system_monitor.get_system_metrics()
        except Exception:
            pass

    rag_stats = {"backend": "unavailable"}
    if rag_engine:
        try:
            rag_stats = rag_engine.get_collection_stats()
        except Exception:
            pass

    memory_stats = {"total_agents": 0}
    if memory_manager:
        try:
            memory_stats = await memory_manager.get_memory_stats()
        except Exception:
            pass

    agents_status = {}
    for role, agent_def in AGENT_DEFINITIONS.items():
        agents_status[role] = {
            **agent_def,
            "status": "idle",
        }

    swarm_data = {"phase": "idle"}
    if swarm_orchestrator:
        try:
            swarm_data = swarm_orchestrator.get_swarm_status()
        except Exception:
            pass

    return {
        "ollama": ollama_status,
        "monitor": monitor_status,
        "rag": rag_stats,
        "memory": memory_stats,
        "agents": agents_status,
        "swarm": swarm_data,
        "config": {
            "port": config.port,
            "debug": config.debug,
            "ollama_base_url": config.ollama.base_url,
        },
    }


# ═══════════════════════════════════════════════════════════════════════════
# REST API — System endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    ollama_health = "unavailable"
    if ollama_manager:
        try:
            ollama_health = ollama_manager.health.value
        except Exception:
            ollama_health = "error"

    return {
        "status": "healthy",
        "ollama": ollama_health,
        "timestamp": time.time(),
    }


@app.get("/status")
async def get_status():
    """Full system status."""
    return await _get_full_status()


@app.get("/config")
async def get_config():
    """Current configuration."""
    return {
        "port": config.port,
        "debug": config.debug,
        "ollama": {
            "base_url": config.ollama.base_url,
            "timeout": config.ollama.timeout,
            "max_concurrent": config.ollama.max_concurrent,
            "health_check_interval": config.ollama.health_check_interval,
        },
        "memory_config": {
            "total_ram_gb": config.memory.total_ram_gb,
            "reserved_system_gb": config.memory.reserved_system_gb,
            "max_model_ram_gb": config.memory.max_model_ram_gb,
            "safety_margin_gb": config.memory.safety_margin_gb,
            "unload_idle_after_seconds": config.memory.unload_idle_after_seconds,
            "preload_models": config.memory.preload_models,
        },
        "rag": {
            "chroma_persist_dir": config.rag.chroma_persist_dir,
            "collection_name": config.rag.collection_name,
            "embedding_model": config.rag.embedding_model,
            "chunk_size": config.rag.chunk_size,
            "max_results": config.rag.max_results,
        },
        "model_definitions": {k: {"ram_required_gb": v.ram_required_gb, "roles": v.roles, "quantization": v.quantization} for k, v in MODEL_DEFINITIONS.items()},
        "role_model_map": ROLE_MODEL_MAP,
    }


# ═══════════════════════════════════════════════════════════════════════════
# REST API — Agent endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.get("/agents")
async def list_agents():
    """List all agents with current status."""
    agents = []
    for role, agent_def in AGENT_DEFINITIONS.items():
        model_map = ROLE_MODEL_MAP.get(role, {})
        agent_info = {
            **agent_def,
            "primary_model": model_map.get("primary", "unknown"),
            "fallback_model": model_map.get("fallback"),
            "status": "idle",
        }
        # If swarm_orchestrator is running, get real status
        if swarm_orchestrator:
            try:
                agent_status = swarm_orchestrator.get_agent_status(role)
                if agent_status:
                    agent_info["status"] = agent_status.get("status", "idle")
            except Exception:
                pass
        agents.append(agent_info)
    return agents


@app.post("/agents/execute")
async def execute_agent(req: ExecuteAgentRequest):
    """Execute a single agent and return the result."""
    if not swarm_orchestrator:
        raise HTTPException(status_code=503, detail="Swarm orchestrator not available")

    if req.role not in AGENT_DEFINITIONS:
        raise HTTPException(status_code=400, detail=f"Invalid agent role: {req.role}")

    try:
        result = await swarm_orchestrator.execute_agent(
            role=req.role, task=req.task, context=req.context or ""
        )

        # Store in memory
        if memory_manager:
            agent_def = AGENT_DEFINITIONS.get(req.role, {})
            agent_id = agent_def.get("id", req.role)
            await memory_manager.add_turn(agent_id, "user", req.task)
            await memory_manager.add_turn(agent_id, "assistant", result or "")

        return {
            "role": req.role,
            "result": result,
            "tokens": len(result.split()) if result else 0,
            "status": "complete",
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/agents/execute-stream")
async def execute_agent_stream(req: ExecuteAgentRequest):
    """SSE streaming execution of a single agent."""
    if not swarm_orchestrator:
        raise HTTPException(status_code=503, detail="Swarm orchestrator not available")

    if req.role not in AGENT_DEFINITIONS:
        raise HTTPException(status_code=400, detail=f"Invalid agent role: {req.role}")

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            async for chunk in swarm_orchestrator.execute_agent_stream(
                role=req.role, task=req.task, context=req.context or ""
            ):
                data = json.dumps({
                    "agent_role": chunk.agent_role,
                    "agent_name": chunk.agent_name,
                    "text": chunk.text,
                    "progress_pct": chunk.progress_pct,
                    "tokens_generated": chunk.tokens_generated,
                    "done": chunk.done,
                })
                yield f"data: {data}\n\n"

                if chunk.done:
                    break
        except Exception as exc:
            error_data = json.dumps({"error": str(exc), "done": True})
            yield f"data: {error_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ═══════════════════════════════════════════════════════════════════════════
# REST API — Swarm endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.post("/swarm/launch")
async def launch_swarm(req: LaunchSwarmRequest):
    """Launch a multi-agent swarm."""
    if not swarm_orchestrator:
        raise HTTPException(status_code=503, detail="Swarm orchestrator not available")

    if req.mode not in ("sequential", "pipeline", "collaborative"):
        raise HTTPException(status_code=400, detail=f"Invalid swarm mode: {req.mode}")

    try:
        # Launch in background so the response isn't blocked
        asyncio.create_task(
            swarm_orchestrator.launch_swarm(
                mission=req.mission,
                mode=req.mode,
                agent_roles=req.agent_roles,
            )
        )
        return {
            "status": "launched",
            "mission": req.mission[:300],
            "mode": req.mode,
            "agent_roles": req.agent_roles or "all",
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/swarm/status")
async def get_swarm_status():
    """Current swarm status."""
    if not swarm_orchestrator:
        return {"phase": "idle", "is_running": False}
    try:
        return swarm_orchestrator.get_swarm_status()
    except Exception:
        return {"phase": "idle", "is_running": False}


@app.post("/swarm/cancel")
async def cancel_swarm():
    """Cancel running swarm."""
    if not swarm_orchestrator:
        return {"status": "no_swarm_running"}
    try:
        await swarm_orchestrator.cancel_swarm()
        return {"status": "cancelled"}
    except Exception:
        return {"status": "no_swarm_running"}


# ═══════════════════════════════════════════════════════════════════════════
# REST API — RAG endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.post("/rag/search")
async def rag_search(req: RAGSearchRequest):
    """Search the knowledge base."""
    if not rag_engine:
        raise HTTPException(status_code=503, detail="RAG engine not available")
    return rag_engine.search(req.query, max_results=req.max_results)


@app.post("/rag/ingest")
async def rag_ingest(req: RAGIngestRequest):
    """Ingest documents into the knowledge base."""
    if not rag_engine:
        raise HTTPException(status_code=503, detail="RAG engine not available")
    return rag_engine.ingest_documents(req.documents)


@app.get("/rag/stats")
async def rag_stats():
    """Collection stats."""
    if not rag_engine:
        return {"backend": "unavailable"}
    return rag_engine.get_collection_stats()


# ═══════════════════════════════════════════════════════════════════════════
# REST API — Monitoring endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.get("/monitor/metrics")
async def get_monitor_metrics():
    """Real-time system metrics."""
    if not system_monitor:
        raise HTTPException(status_code=503, detail="System monitor not available")
    return await system_monitor.get_system_metrics()


@app.get("/monitor/models")
async def get_monitor_models():
    """Active model info."""
    if not system_monitor:
        raise HTTPException(status_code=503, detail="System monitor not available")
    return await system_monitor.get_model_metrics()


@app.get("/monitor/dashboard")
async def get_monitor_dashboard():
    """Complete dashboard data."""
    if not system_monitor:
        raise HTTPException(status_code=503, detail="System monitor not available")
    return await system_monitor.get_dashboard_data()


# ═══════════════════════════════════════════════════════════════════════════
# REST API — Demo endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.post("/demo/roast")
async def demo_roast(req: DemoRoastRequest):
    """Hinglish roast demo."""
    if not ollama_manager:
        raise HTTPException(status_code=503, detail="Ollama not available — using fallback")

    prompt = (
        f"Tum ek savage Hinglish roaster ho. {req.name} ke baare mein "
        f"{req.topic} pe ek hilarious Hinglish roast likho. "
        "Fun aur witty rakhna, zyada offensive mat hona. "
        "Hinglish mein likho (Hindi + English mix)."
    )
    try:
        result = await ollama_manager.generate(
            model="gemma2:2b",
            prompt=prompt,
            system="You are a witty Hinglish roaster. Be funny, not mean.",
        )
        return {"roast": result.text, "name": req.name, "topic": req.topic}
    except Exception as exc:
        # Fallback roast
        return {
            "roast": (
                f"Arre {req.name}, {req.topic} pe baat kar raha hai? "
                "Pehle khud ko toh dekh le! 😂 "
                "Tu itna confused hai ki GPS bhi tujhe drop kar dega!"
            ),
            "name": req.name,
            "topic": req.topic,
            "fallback": True,
        }


@app.post("/demo/roast/stream")
async def demo_roast_stream(req: DemoRoastRequest):
    """SSE streaming Hinglish roast."""
    if not ollama_manager:
        raise HTTPException(status_code=503, detail="Ollama not available")

    prompt = (
        f"Tum ek savage Hinglish roaster ho. {req.name} ke baare mein "
        f"{req.topic} pe ek hilarious Hinglish roast likho. "
        "Fun aur witty rakhna, zyada offensive mat hona."
    )

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            async for chunk in ollama_manager.generate_stream(
                model="gemma2:2b",
                prompt=prompt,
                system="You are a witty Hinglish roaster. Be funny, not mean.",
            ):
                data = json.dumps({"text": chunk.text, "done": chunk.done})
                yield f"data: {data}\n\n"
                if chunk.done:
                    break
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc), 'done': True})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@app.post("/demo/temperature")
async def demo_temperature(req: DemoTemperatureRequest):
    """Temperature comparison demo."""
    if not ollama_manager:
        raise HTTPException(status_code=503, detail="Ollama not available — using fallback")

    temperatures = req.temperatures or [0.3, 0.7, 1.0]
    results = []

    for temp in temperatures:
        try:
            result = await ollama_manager.generate(
                model="gemma2:2b",
                prompt=req.prompt,
                system="You are a helpful assistant.",
                options={"temperature": temp},
            )
            results.append({
                "temperature": temp,
                "text": result.text,
                "tokens": result.eval_count,
            })
        except Exception as exc:
            results.append({
                "temperature": temp,
                "text": f"[Fallback at temp={temp}] AI responses vary with temperature. "
                        "Higher temperature = more creative, lower = more focused.",
                "fallback": True,
            })

    return {"prompt": req.prompt, "results": results}


@app.post("/demo/image")
async def demo_image(req: DemoImageRequest):
    """Image generation demo (uses Ollama or fallback)."""
    # Ollama doesn't natively generate images, so we use a text-based fallback
    # or llava for description generation
    if ollama_manager:
        try:
            result = await ollama_manager.generate(
                model="gemma2:2b",
                prompt=f"Describe a visual scene based on this prompt in vivid detail, "
                       f"as if describing an image: {req.prompt}",
                system="You are an image description generator. Describe scenes vividly.",
            )
            return {
                "prompt": req.prompt,
                "description": result.text,
                "type": "description",
                "note": "Ollama does not support image generation. This is a text description.",
            }
        except Exception:
            pass

    return {
        "prompt": req.prompt,
        "description": f"A vivid visualization of: {req.prompt}",
        "type": "fallback",
        "note": "Image generation unavailable — this is a fallback description.",
    }


# ═══════════════════════════════════════════════════════════════════════════
# REST API — Model endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.get("/models")
async def list_models():
    """List available models."""
    if ollama_manager:
        models = await ollama_manager.list_available_models()
        return {"models": models, "definitions": {k: {"ram_required_gb": v.ram_required_gb, "roles": v.roles} for k, v in MODEL_DEFINITIONS.items()}}
    return {"models": list(MODEL_DEFINITIONS.keys()), "definitions": {k: {"ram_required_gb": v.ram_required_gb, "roles": v.roles} for k, v in MODEL_DEFINITIONS.items()}}


@app.get("/models/active")
async def list_active_models():
    """List currently loaded models."""
    if ollama_manager:
        running = await ollama_manager.list_running_models()
        return {"active_models": running, "tracked": ollama_manager.get_status().get("loaded_models", [])}
    return {"active_models": [], "tracked": []}


@app.post("/models/load")
async def load_model(req: LoadModelRequest):
    """Load a model into memory."""
    if not ollama_manager:
        raise HTTPException(status_code=503, detail="Ollama not available")
    success = await ollama_manager.load_model(req.model_name)
    if success:
        return {"status": "loaded", "model": req.model_name}
    raise HTTPException(status_code=500, detail=f"Failed to load model: {req.model_name}")


@app.post("/models/unload")
async def unload_model(req: LoadModelRequest):
    """Unload a model from memory."""
    if not ollama_manager:
        raise HTTPException(status_code=503, detail="Ollama not available")
    success = await ollama_manager.unload_model(req.model_name)
    if success:
        return {"status": "unloaded", "model": req.model_name}
    raise HTTPException(status_code=500, detail=f"Failed to unload model: {req.model_name}")


# ═══════════════════════════════════════════════════════════════════════════
# REST API — Orchestration (Mission) endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.post("/mission/start")
async def start_mission(req: MissionStartRequest):
    """Start a new orchestration mission."""
    if not orchestration_engine:
        raise HTTPException(status_code=503, detail="Orchestration engine not available")
    try:
        # Run in background so response isn't blocked
        mission_id_holder = {}

        async def _run():
            mission_id = await orchestration_engine.start_mission(req.description)
            mission_id_holder["id"] = mission_id

        asyncio.create_task(_run())
        return {"status": "started", "description": req.description[:300]}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/mission/{mission_id}/status")
async def get_mission_status(mission_id: str):
    """Get mission status."""
    if not orchestration_engine:
        raise HTTPException(status_code=503, detail="Orchestration engine not available")
    status = await orchestration_engine.get_mission_status(mission_id)
    if status is None:
        raise HTTPException(status_code=404, detail=f"Mission not found: {mission_id}")
    return status


@app.get("/missions")
async def list_missions():
    """List all missions."""
    if not orchestration_engine:
        return {"missions": []}
    return {"missions": await orchestration_engine.list_missions()}


@app.post("/mission/{mission_id}/cancel")
async def cancel_mission(mission_id: str):
    """Cancel a running mission."""
    if not orchestration_engine:
        raise HTTPException(status_code=503, detail="Orchestration engine not available")
    success = await orchestration_engine.cancel_mission(mission_id)
    if success:
        return {"status": "cancelled", "mission_id": mission_id}
    raise HTTPException(status_code=400, detail=f"Cannot cancel mission: {mission_id}")


@app.post("/reveal/start")
async def start_reveal(req: RevealStartRequest):
    """Start the Final Reveal presentation."""
    if not orchestration_engine:
        raise HTTPException(status_code=503, detail="Orchestration engine not available")
    try:
        asyncio.create_task(orchestration_engine.execute_reveal(req.problem))
        return {"status": "started", "problem": req.problem[:300]}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/reveal/phase")
async def get_reveal_phase():
    """Get current reveal phase."""
    if not orchestration_engine:
        return {"active": False}
    phase = await orchestration_engine.get_reveal_phase()
    if phase is None:
        return {"active": False}
    return {"active": True, **phase}


@app.post("/reveal/advance")
async def advance_reveal():
    """Advance to the next reveal phase."""
    if not orchestration_engine:
        raise HTTPException(status_code=503, detail="Orchestration engine not available")
    result = await orchestration_engine.advance_reveal()
    if result is None:
        return {"active": False, "message": "No active reveal"}
    return result


# ═══════════════════════════════════════════════════════════════════════════
# REST API — Memory endpoints
# ═══════════════════════════════════════════════════════════════════════════


@app.get("/memory/{agent_id}")
async def get_agent_memory(agent_id: str):
    """Get agent memory."""
    if not memory_manager:
        raise HTTPException(status_code=503, detail="Memory manager not available")
    context = await memory_manager.get_context(agent_id)
    history = await memory_manager.get_history(agent_id)
    return {"agent_id": agent_id, "context": context, "recent_history": history}


@app.delete("/memory/{agent_id}")
async def clear_agent_memory(agent_id: str):
    """Clear agent memory."""
    if not memory_manager:
        raise HTTPException(status_code=503, detail="Memory manager not available")
    success = await memory_manager.clear_agent_memory(agent_id)
    if success:
        return {"status": "cleared", "agent_id": agent_id}
    raise HTTPException(status_code=404, detail=f"Agent not found: {agent_id}")


@app.get("/memory/stats")
async def memory_stats():
    """Memory stats for all agents."""
    if not memory_manager:
        return {"total_agents": 0}
    return await memory_manager.get_memory_stats()
