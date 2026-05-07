"""
AI Mission Control Engine - Ollama Manager
Core module managing Ollama model lifecycle, RAM management, and inference.

Responsibilities:
  - Communicate with Ollama via HTTP API (http://localhost:11434)
  - Model lifecycle: load / unload / check models
  - RAM tracking & auto-unload under memory pressure (LRU eviction)
  - Sequential inference queue (single-model-at-a-time hardware constraint)
  - Periodic health checks
  - Streaming response support via async generators
  - Graceful fallback with mock responses when Ollama is unavailable
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import (
    Any,
    AsyncGenerator,
    Callable,
    Coroutine,
    Dict,
    List,
    Optional,
    Tuple,
)

import httpx

from app.config import (
    MODEL_DEFINITIONS,
    ROLE_MODEL_MAP,
    AppConfig,
    MemoryConfig,
    ModelConfig,
    OllamaConfig,
    config,
)

logger = logging.getLogger("ai-engine.ollama_manager")

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


class ModelStatus(str, Enum):
    """Status of a model from the manager's perspective."""

    NOT_LOADED = "not_loaded"
    LOADING = "loading"
    LOADED = "loaded"
    UNLOADING = "unloading"
    ERROR = "error"


class HealthStatus(str, Enum):
    """Ollama daemon health."""

    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class LoadedModelInfo:
    """Tracks runtime metadata for a model that is currently in memory."""

    name: str
    ram_required_gb: float
    loaded_at: float
    last_used_at: float
    status: ModelStatus = ModelStatus.LOADED
    inference_count: int = 0
    total_inference_seconds: float = 0.0


@dataclass
class InferenceRequest:
    """Internal representation of a queued inference job."""

    request_id: str
    model: str
    prompt: str
    system: Optional[str]
    stream: bool
    created_at: float = field(default_factory=time.time)
    future: asyncio.Future = field(default=None)
    # For streaming, we use a queue that the consumer reads from
    stream_queue: asyncio.Queue = field(default=None)


@dataclass
class GenerationResult:
    """Non-streaming generation result."""

    text: str
    model: str
    total_duration_ns: int = 0
    load_duration_ns: int = 0
    prompt_eval_count: int = 0
    eval_count: int = 0
    done: bool = True


@dataclass
class StreamChunk:
    """Single chunk emitted during streaming generation."""

    text: str
    model: str
    done: bool = False
    total_duration_ns: int = 0
    eval_count: int = 0


# ---------------------------------------------------------------------------
# Logging / activity helpers
# ---------------------------------------------------------------------------

_activity_callbacks: List[Callable[[Dict[str, Any]], Coroutine]] = []


def register_activity_callback(
    cb: Callable[[Dict[str, Any]], Coroutine],
) -> None:
    """Register an async callback that receives activity events."""
    _activity_callbacks.append(cb)


async def _emit_activity(event: Dict[str, Any]) -> None:
    """Fire-and-forget emit to all registered activity callbacks."""
    for cb in _activity_callbacks:
        try:
            await cb(event)
        except Exception:
            logger.debug("Activity callback error", exc_info=True)


# ---------------------------------------------------------------------------
# OllamaManager – singleton
# ---------------------------------------------------------------------------


class OllamaManager:
    """
    Central manager for Ollama model lifecycle, RAM bookkeeping, and inference.

    Design notes
    ------------
    * All public methods are ``async``.
    * Inference requests are serialised through an internal queue so that only
      one model runs at a time (hardware constraint on a 16 GB machine).
    * RAM is tracked in-process; when the estimated usage exceeds the
      configured ceiling the LRU model is evicted.
    * When the Ollama daemon is unreachable, every call gracefully falls back
      to a mock response so the rest of the system keeps working.
    """

    _instance: Optional["OllamaManager"] = None
    _lock: asyncio.Lock = asyncio.Lock()

    # ---- singleton accessor ------------------------------------------------

    @classmethod
    async def get_instance(cls) -> "OllamaManager":
        """Return (and lazily create) the global singleton."""
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    instance = cls()
                    await instance.start()
                    cls._instance = instance
        return cls._instance

    @classmethod
    def get_instance_sync(cls) -> Optional["OllamaManager"]:
        """Synchronous accessor – returns ``None`` if not yet initialised."""
        return cls._instance

    # ---- construction (private – use get_instance) -------------------------

    def __init__(self) -> None:
        self._cfg: AppConfig = config
        self._ollama_cfg: OllamaConfig = self._cfg.ollama
        self._mem_cfg: MemoryConfig = self._cfg.memory

        # HTTP client (created in start())
        self._client: Optional[httpx.AsyncClient] = None

        # Models currently tracked as loaded in RAM
        self._loaded_models: Dict[str, LoadedModelInfo] = {}

        # Health
        self._health: HealthStatus = HealthStatus.UNKNOWN
        self._last_health_check: float = 0.0
        self._health_task: Optional[asyncio.Task] = None

        # Idle-unload sweeper
        self._sweeper_task: Optional[asyncio.Task] = None

        # Inference queue – sequential execution
        self._inference_queue: asyncio.Queue[InferenceRequest] = asyncio.Queue()
        self._inference_worker_task: Optional[asyncio.Task] = None
        self._is_running: bool = False

        # Guard so only one inference runs at a time
        self._inference_semaphore: asyncio.Semaphore = asyncio.Semaphore(
            self._ollama_cfg.max_concurrent
        )

    # ---- lifecycle ---------------------------------------------------------

    async def start(self) -> None:
        """Initialise the manager: HTTP client, health-check loop, queue worker."""
        if self._is_running:
            return

        self._client = httpx.AsyncClient(
            base_url=self._ollama_cfg.base_url,
            timeout=httpx.Timeout(
                connect=10.0,
                read=float(self._ollama_cfg.timeout),
                write=10.0,
                pool=10.0,
            ),
        )

        # Initial health check
        await self.check_health()

        # Start background tasks
        self._health_task = asyncio.create_task(self._health_check_loop())
        self._sweeper_task = asyncio.create_task(self._idle_sweeper_loop())
        self._inference_worker_task = asyncio.create_task(self._inference_worker())

        self._is_running = True
        logger.info(
            "OllamaManager started – health=%s, base_url=%s",
            self._health.value,
            self._ollama_cfg.base_url,
        )
        await _emit_activity(
            {
                "type": "manager_started",
                "health": self._health.value,
                "base_url": self._ollama_cfg.base_url,
                "timestamp": time.time(),
            }
        )

        # Preload configured models (best-effort)
        for model_name in self._mem_cfg.preload_models:
            asyncio.create_task(self._preload_model(model_name))

    async def stop(self) -> None:
        """Gracefully shut down the manager."""
        self._is_running = False
        for task in (
            self._health_task,
            self._sweeper_task,
            self._inference_worker_task,
        ):
            if task and not task.done():
                task.cancel()
        if self._client:
            await self._client.aclose()
            self._client = None
        self._loaded_models.clear()
        logger.info("OllamaManager stopped")
        await _emit_activity(
            {"type": "manager_stopped", "timestamp": time.time()}
        )

    # ---- health check ------------------------------------------------------

    async def check_health(self) -> HealthStatus:
        """Verify Ollama daemon is reachable and update internal state."""
        try:
            resp = await self._client.get("/api/tags", timeout=5.0)
            if resp.status_code == 200:
                self._health = HealthStatus.HEALTHY
            else:
                self._health = HealthStatus.UNHEALTHY
                logger.warning("Ollama returned status %d", resp.status_code)
        except (httpx.HTTPError, Exception) as exc:
            self._health = HealthStatus.UNHEALTHY
            logger.warning("Ollama health check failed: %s", exc)

        self._last_health_check = time.time()
        return self._health

    @property
    def health(self) -> HealthStatus:
        return self._health

    async def _health_check_loop(self) -> None:
        """Background task: periodic health probes."""
        while self._is_running:
            try:
                await asyncio.sleep(self._ollama_cfg.health_check_interval)
                await self.check_health()
            except asyncio.CancelledError:
                return
            except Exception:
                logger.debug("Health check loop error", exc_info=True)

    # ---- RAM bookkeeping ---------------------------------------------------

    @property
    def used_ram_gb(self) -> float:
        """Total estimated RAM used by currently loaded models."""
        return sum(m.ram_required_gb for m in self._loaded_models.values())

    @property
    def available_ram_gb(self) -> float:
        """RAM available for additional models."""
        ceiling = (
            self._mem_cfg.total_ram_gb
            - self._mem_cfg.reserved_system_gb
            - self._mem_cfg.safety_margin_gb
        )
        return max(0.0, ceiling - self.used_ram_gb)

    @property
    def max_model_ram_gb(self) -> float:
        return self._mem_cfg.max_model_ram_gb

    def _can_fit(self, ram_required_gb: float) -> bool:
        """Return True if a model needing *ram_required_gb* can be loaded."""
        return ram_required_gb <= self.available_ram_gb

    async def _ensure_ram(self, ram_required_gb: float) -> bool:
        """
        Evict LRU models until *ram_required_gb* is free.
        Returns True if enough RAM was freed, False otherwise.
        """
        if ram_required_gb <= self.available_ram_gb:
            return True

        # Sort loaded models by last_used_at ascending (LRU first)
        sorted_models = sorted(
            self._loaded_models.values(), key=lambda m: m.last_used_at
        )

        for model_info in sorted_models:
            if self.available_ram_gb >= ram_required_gb:
                break
            await self.unload_model(model_info.name, reason="ram_pressure")

        return self.available_ram_gb >= ram_required_gb

    # ---- model lifecycle ---------------------------------------------------

    async def list_available_models(self) -> List[Dict[str, Any]]:
        """
        List models available on the Ollama server (pulled / created).
        Returns an empty list when Ollama is unreachable.
        """
        if self._health != HealthStatus.HEALTHY:
            return list(MODEL_DEFINITIONS.keys())

        try:
            resp = await self._client.get("/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                return [m.get("name", "") for m in data.get("models", [])]
        except httpx.HTTPError as exc:
            logger.warning("Failed to list models: %s", exc)
        return []

    async def list_running_models(self) -> List[Dict[str, Any]]:
        """
        List models currently loaded in Ollama's memory (via /api/ps).
        """
        if self._health != HealthStatus.HEALTHY:
            return []

        try:
            resp = await self._client.get("/api/ps")
            if resp.status_code == 200:
                data = resp.json()
                return data.get("models", [])
        except httpx.HTTPError as exc:
            logger.warning("Failed to list running models: %s", exc)
        return []

    async def load_model(self, model_name: str) -> bool:
        """
        Ensure a model is loaded into Ollama's memory.
        Ollama lazy-loads on first inference, but we can trigger it
        with a tiny generation request.

        Returns True if the model is ready for inference.
        """
        if model_name in self._loaded_models and self._loaded_models[model_name].status in (
            ModelStatus.LOADED,
            ModelStatus.LOADING,
        ):
            # Already loaded or loading – just update last-used
            self._loaded_models[model_name].last_used_at = time.time()
            return True

        model_def = MODEL_DEFINITIONS.get(model_name)
        if not model_def:
            logger.error("Unknown model: %s", model_name)
            return False

        # Ensure RAM
        if not self._can_fit(model_def.ram_required_gb):
            freed = await self._ensure_ram(model_def.ram_required_gb)
            if not freed:
                logger.error(
                    "Cannot free enough RAM for %s (needs %.1f GB, available %.1f GB)",
                    model_name,
                    model_def.ram_required_gb,
                    self.available_ram_gb,
                )
                return False

        # Mark as loading
        self._loaded_models[model_name] = LoadedModelInfo(
            name=model_name,
            ram_required_gb=model_def.ram_required_gb,
            loaded_at=time.time(),
            last_used_at=time.time(),
            status=ModelStatus.LOADING,
        )

        await _emit_activity(
            {
                "type": "model_loading",
                "model": model_name,
                "ram_required_gb": model_def.ram_required_gb,
                "timestamp": time.time(),
            }
        )

        try:
            # Ollama loads a model on first use.  We send a minimal prompt
            # to trigger the load and confirm the model is ready.
            resp = await self._client.post(
                "/api/generate",
                json={
                    "model": model_name,
                    "prompt": "ready",
                    "stream": False,
                    "options": {"num_predict": 1},
                },
            )
            if resp.status_code == 200:
                self._loaded_models[model_name].status = ModelStatus.LOADED
                logger.info("Model loaded: %s", model_name)
                await _emit_activity(
                    {
                        "type": "model_loaded",
                        "model": model_name,
                        "ram_used_gb": self.used_ram_gb,
                        "timestamp": time.time(),
                    }
                )
                return True
            else:
                self._loaded_models[model_name].status = ModelStatus.ERROR
                logger.error(
                    "Failed to load model %s – status %d", model_name, resp.status_code
                )
                del self._loaded_models[model_name]
                return False
        except httpx.HTTPError as exc:
            self._loaded_models[model_name].status = ModelStatus.ERROR
            del self._loaded_models[model_name]
            logger.error("Failed to load model %s: %s", model_name, exc)
            return False

    async def unload_model(
        self, model_name: str, reason: str = "manual"
    ) -> bool:
        """
        Unload a model from Ollama's memory.
        Ollama unloads when we DELETE the model blob, but this also removes
        it from disk.  Instead, we simply track it as unloaded in our
        bookkeeping and let Ollama's own LRU handle the actual unload.

        However, if we want an explicit unload we can use a keep_alive of 0
        which tells Ollama to release the model immediately.
        """
        if model_name not in self._loaded_models:
            logger.debug("Model %s not tracked as loaded", model_name)
            return True

        self._loaded_models[model_name].status = ModelStatus.UNLOADING

        try:
            # Setting keep_alive=0 tells Ollama to unload immediately
            resp = await self._client.post(
                "/api/generate",
                json={
                    "model": model_name,
                    "keep_alive": 0,
                },
            )
            # 200 or 404 both mean the model is no longer loaded
            del self._loaded_models[model_name]
            logger.info("Model unloaded: %s (reason=%s)", model_name, reason)
            await _emit_activity(
                {
                    "type": "model_unloaded",
                    "model": model_name,
                    "reason": reason,
                    "ram_used_gb": self.used_ram_gb,
                    "timestamp": time.time(),
                }
            )
            return True
        except httpx.HTTPError as exc:
            logger.warning("Unload request failed for %s: %s", model_name, exc)
            # Still remove from tracking – Ollama might be down
            del self._loaded_models[model_name]
            return False

    async def model_status(self, model_name: str) -> ModelStatus:
        """Return the current status of a model."""
        info = self._loaded_models.get(model_name)
        if info is None:
            return ModelStatus.NOT_LOADED
        return info.status

    def get_model_for_role(self, role: str) -> Tuple[str, Optional[str]]:
        """
        Return (primary_model, fallback_model) for a given role.
        """
        mapping = ROLE_MODEL_MAP.get(role, {})
        primary = mapping.get("primary", "gemma2:2b")
        fallback = mapping.get("fallback")
        return primary, fallback

    # ---- idle sweeper ------------------------------------------------------

    async def _idle_sweeper_loop(self) -> None:
        """Background task: unload models idle longer than threshold."""
        while self._is_running:
            try:
                await asyncio.sleep(30)  # Check every 30 s
                now = time.time()
                to_unload: List[str] = []
                for name, info in self._loaded_models.items():
                    if info.status != ModelStatus.LOADED:
                        continue
                    idle_seconds = now - info.last_used_at
                    if idle_seconds > self._mem_cfg.unload_idle_after_seconds:
                        to_unload.append(name)

                for name in to_unload:
                    await self.unload_model(name, reason="idle_timeout")

            except asyncio.CancelledError:
                return
            except Exception:
                logger.debug("Idle sweeper error", exc_info=True)

    # ---- preload -----------------------------------------------------------

    async def _preload_model(self, model_name: str) -> None:
        """Best-effort preload during startup."""
        if self._health != HealthStatus.HEALTHY:
            logger.info("Skipping preload of %s – Ollama not healthy", model_name)
            return
        try:
            success = await self.load_model(model_name)
            if success:
                logger.info("Preloaded model: %s", model_name)
            else:
                logger.warning("Preload failed for: %s", model_name)
        except Exception:
            logger.warning("Preload error for %s", model_name, exc_info=True)

    # ---- inference: public API ---------------------------------------------

    async def generate(
        self,
        model: str,
        prompt: str,
        system: Optional[str] = None,
        role: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> GenerationResult:
        """
        Non-streaming generation.  Submits to the sequential queue and
        waits for the result.

        Falls back to a mock response when Ollama is unavailable.
        """
        # Resolve model from role if needed
        if role and not model:
            model, _ = self.get_model_for_role(role)

        request_id = str(uuid.uuid4())[:8]
        future: asyncio.Future[GenerationResult] = asyncio.get_event_loop().create_future()

        req = InferenceRequest(
            request_id=request_id,
            model=model,
            prompt=prompt,
            system=system,
            stream=False,
            future=future,
        )

        await _emit_activity(
            {
                "type": "inference_queued",
                "request_id": request_id,
                "model": model,
                "stream": False,
                "timestamp": time.time(),
            }
        )

        await self._inference_queue.put(req)
        return await future

    async def generate_stream(
        self,
        model: str,
        prompt: str,
        system: Optional[str] = None,
        role: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> AsyncGenerator[StreamChunk, None]:
        """
        Streaming generation.  Yields ``StreamChunk`` objects as they arrive
        from Ollama.

        Falls back to a single mock chunk when Ollama is unavailable.
        """
        if role and not model:
            model, _ = self.get_model_for_role(role)

        request_id = str(uuid.uuid4())[:8]
        stream_queue: asyncio.Queue[Optional[StreamChunk]] = asyncio.Queue()

        req = InferenceRequest(
            request_id=request_id,
            model=model,
            prompt=prompt,
            system=system,
            stream=True,
            stream_queue=stream_queue,
        )

        await _emit_activity(
            {
                "type": "inference_queued",
                "request_id": request_id,
                "model": model,
                "stream": True,
                "timestamp": time.time(),
            }
        )

        await self._inference_queue.put(req)

        # Read chunks until we get None (sentinel)
        while True:
            chunk = await stream_queue.get()
            if chunk is None:
                return
            yield chunk

    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        role: Optional[str] = None,
        stream: bool = False,
    ) -> Any:
        """
        Chat-completion endpoint wrapper.
        For now delegates to generate() by concatenating messages.
        """
        # Build a single prompt from messages
        parts: List[str] = []
        system_text: Optional[str] = None
        for msg in messages:
            role_tag = msg.get("role", "user")
            content = msg.get("content", "")
            if role_tag == "system":
                system_text = content
            else:
                parts.append(f"{role_tag.capitalize()}: {content}")
        prompt = "\n".join(parts)

        if stream:
            return self.generate_stream(model=model, prompt=prompt, system=system_text, role=role)
        else:
            return await self.generate(model=model, prompt=prompt, system=system_text, role=role)

    # ---- inference: internal queue worker -----------------------------------

    async def _inference_worker(self) -> None:
        """
        Consumes the inference queue one item at a time and executes
        the request against Ollama (or falls back to mock).
        """
        while self._is_running:
            try:
                req = await self._inference_queue.get()

                await _emit_activity(
                    {
                        "type": "inference_started",
                        "request_id": req.request_id,
                        "model": req.model,
                        "timestamp": time.time(),
                    }
                )

                async with self._inference_semaphore:
                    try:
                        result = await self._execute_inference(req)
                        if not req.stream and req.future and not req.future.done():
                            req.future.set_result(result)
                    except Exception as exc:
                        logger.error(
                            "Inference error for %s: %s", req.request_id, exc
                        )
                        if not req.stream and req.future and not req.future.done():
                            req.future.set_result(
                                await self._mock_response(req.model, req.prompt)
                            )
                        elif req.stream and req.stream_queue:
                            await req.stream_queue.put(None)

            except asyncio.CancelledError:
                return
            except Exception:
                logger.debug("Inference worker error", exc_info=True)

    async def _execute_inference(self, req: InferenceRequest) -> GenerationResult:
        """Run a single inference request, with model auto-load and fallback."""

        # Try to ensure model is loaded
        model_ok = await self.load_model(req.model)
        if not model_ok:
            # Try fallback model
            role = None
            for r, mapping in ROLE_MODEL_MAP.items():
                if mapping.get("primary") == req.model:
                    role = r
                    break
            if role:
                _, fallback = self.get_model_for_role(role)
                if fallback and fallback != req.model:
                    logger.info(
                        "Trying fallback model %s for %s", fallback, req.model
                    )
                    model_ok = await self.load_model(fallback)
                    if model_ok:
                        req.model = fallback

        # Update last-used timestamp
        if req.model in self._loaded_models:
            self._loaded_models[req.model].last_used_at = time.time()
            self._loaded_models[req.model].inference_count += 1

        # If Ollama is not healthy, return mock
        if self._health != HealthStatus.HEALTHY:
            mock = await self._mock_response(req.model, req.prompt)
            if req.stream and req.stream_queue:
                await req.stream_queue.put(
                    StreamChunk(text=mock.text, model=mock.model, done=True)
                )
                await req.stream_queue.put(None)
            return mock

        if req.stream:
            return await self._execute_streaming(req)
        else:
            return await self._execute_non_streaming(req)

    async def _execute_non_streaming(
        self, req: InferenceRequest
    ) -> GenerationResult:
        """Execute a non-streaming /api/generate request."""
        payload: Dict[str, Any] = {
            "model": req.model,
            "prompt": req.prompt,
            "stream": False,
        }
        if req.system:
            payload["system"] = req.system

        start = time.time()
        try:
            resp = await self._client.post("/api/generate", json=payload)
            elapsed = time.time() - start
            if req.model in self._loaded_models:
                self._loaded_models[req.model].total_inference_seconds += elapsed

            if resp.status_code == 200:
                data = resp.json()
                result = GenerationResult(
                    text=data.get("response", ""),
                    model=data.get("model", req.model),
                    total_duration_ns=data.get("total_duration", 0),
                    load_duration_ns=data.get("load_duration", 0),
                    prompt_eval_count=data.get("prompt_eval_count", 0),
                    eval_count=data.get("eval_count", 0),
                    done=data.get("done", True),
                )
                await _emit_activity(
                    {
                        "type": "inference_completed",
                        "request_id": req.request_id,
                        "model": req.model,
                        "elapsed_seconds": round(elapsed, 2),
                        "eval_count": result.eval_count,
                        "timestamp": time.time(),
                    }
                )
                return result
            else:
                logger.error(
                    "Ollama generate returned %d: %s",
                    resp.status_code,
                    resp.text[:200],
                )
                return await self._mock_response(req.model, req.prompt)

        except httpx.HTTPError as exc:
            logger.error("Ollama HTTP error: %s", exc)
            return await self._mock_response(req.model, req.prompt)

    async def _execute_streaming(
        self, req: InferenceRequest
    ) -> GenerationResult:
        """Execute a streaming /api/generate request, pushing chunks to the queue."""
        payload: Dict[str, Any] = {
            "model": req.model,
            "prompt": req.prompt,
            "stream": True,
        }
        if req.system:
            payload["system"] = req.system

        collected_text = ""
        start = time.time()
        try:
            async with self._client.stream(
                "POST", "/api/generate", json=payload
            ) as resp:
                if resp.status_code != 200:
                    error_body = await resp.aread()
                    logger.error(
                        "Ollama stream returned %d: %s",
                        resp.status_code,
                        error_body[:200],
                    )
                    mock = await self._mock_response(req.model, req.prompt)
                    await req.stream_queue.put(
                        StreamChunk(text=mock.text, model=mock.model, done=True)
                    )
                    await req.stream_queue.put(None)
                    return mock

                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    chunk_text = data.get("response", "")
                    done = data.get("done", False)
                    collected_text += chunk_text

                    chunk = StreamChunk(
                        text=chunk_text,
                        model=data.get("model", req.model),
                        done=done,
                        total_duration_ns=data.get("total_duration", 0),
                        eval_count=data.get("eval_count", 0),
                    )
                    await req.stream_queue.put(chunk)

                    if done:
                        break

            elapsed = time.time() - start
            if req.model in self._loaded_models:
                self._loaded_models[req.model].total_inference_seconds += elapsed

            await _emit_activity(
                {
                    "type": "inference_completed",
                    "request_id": req.request_id,
                    "model": req.model,
                    "elapsed_seconds": round(elapsed, 2),
                    "stream": True,
                    "timestamp": time.time(),
                }
            )

            return GenerationResult(
                text=collected_text,
                model=req.model,
                done=True,
            )

        except httpx.HTTPError as exc:
            logger.error("Ollama stream HTTP error: %s", exc)
            mock = await self._mock_response(req.model, req.prompt)
            await req.stream_queue.put(
                StreamChunk(text=mock.text, model=mock.model, done=True)
            )
            await req.stream_queue.put(None)
            return mock
        finally:
            # Sentinel to signal the consumer we're done
            await req.stream_queue.put(None)

    # ---- mock / fallback ---------------------------------------------------

    async def _mock_response(
        self, model: str, prompt: str
    ) -> GenerationResult:
        """
        Generate a deterministic mock response when Ollama is unavailable.
        The content varies by model role to make the demo feel realistic.
        """
        await _emit_activity(
            {
                "type": "mock_response",
                "model": model,
                "timestamp": time.time(),
            }
        )

        # Find the role for this model
        roles: List[str] = []
        model_def = MODEL_DEFINITIONS.get(model)
        if model_def:
            roles = model_def.roles

        # Build role-appropriate mock text
        role_responses: Dict[str, str] = {
            "architect": (
                "Based on my architectural analysis, I recommend a microservices "
                "approach with clear service boundaries. Key considerations include "
                "data consistency across services, fault isolation, and independent "
                "deployability. I suggest using an event-driven communication pattern "
                "with a message broker for inter-service coordination."
            ),
            "security": (
                "Security assessment complete. I've identified several areas "
                "requiring attention: input validation on all API endpoints, "
                "implementation of rate limiting, and enforcement of TLS 1.3 for "
                "all communications. Additionally, secrets should be managed through "
                "a dedicated vault service rather than environment variables."
            ),
            "qa": (
                "Test plan generated. I recommend a multi-layered testing strategy: "
                "unit tests for core logic (target 90% coverage), integration tests "
                "for API contracts, and end-to-end tests for critical user journeys. "
                "Edge cases to consider include timeout handling and concurrent access "
                "scenarios."
            ),
            "devops": (
                "Infrastructure recommendation: Containerize all services with "
                "Docker, orchestrate with Kubernetes, and implement a CI/CD pipeline "
                "with automated deployment stages. Monitor with Prometheus + Grafana. "
                "Use infrastructure-as-code (Terraform) for reproducible environments."
            ),
            "researcher": (
                "Research findings: I've analyzed the current landscape and "
                "identified relevant patterns and best practices. The key insight is "
                "that similar systems have successfully used a layered architecture "
                "with clear separation of concerns. Recent papers suggest incorporating "
                "observability from the start."
            ),
            "product": (
                "Product analysis: Based on market research and user feedback, "
                "I recommend prioritizing the following features: real-time "
                "collaboration, intuitive onboarding, and comprehensive analytics. "
                "The MVP should focus on core workflow automation with extensibility "
                "hooks for future integrations."
            ),
            "uiux": (
                "Design assessment: The interface should follow a clean, minimal "
                "aesthetic with clear visual hierarchy. Key principles: consistency "
                "in spacing and typography, accessible color contrast ratios (WCAG AA), "
                "and responsive breakpoints for all target devices. Micro-interactions "
                "should provide feedback without adding latency."
            ),
            "summarizer": (
                "Summary: The analysis covers architectural decisions, security "
                "considerations, testing strategy, and deployment approach. All "
                "recommendations align with industry best practices for a scalable, "
                "maintainable system. Next steps include finalizing the tech stack "
                "and setting up the development environment."
            ),
        }

        # Pick the first matching role response, or a generic one
        text = ""
        for r in roles:
            if r in role_responses:
                text = role_responses[r]
                break
        if not text:
            text = (
                f"[Mock response from {model}] Analysis complete. "
                "The system has evaluated the input and generated a comprehensive "
                "response based on available data and patterns. In production mode, "
                "this would contain a detailed, contextual analysis from the model."
            )

        return GenerationResult(
            text=text,
            model=model,
            total_duration_ns=0,
            eval_count=len(text.split()),
            done=True,
        )

    # ---- status / introspection --------------------------------------------

    def get_status(self) -> Dict[str, Any]:
        """Return a snapshot of the manager's current state."""
        loaded: List[Dict[str, Any]] = []
        for name, info in self._loaded_models.items():
            loaded.append(
                {
                    "name": name,
                    "status": info.status.value,
                    "ram_required_gb": info.ram_required_gb,
                    "loaded_at": info.loaded_at,
                    "last_used_at": info.last_used_at,
                    "inference_count": info.inference_count,
                    "total_inference_seconds": round(
                        info.total_inference_seconds, 1
                    ),
                    "idle_seconds": round(time.time() - info.last_used_at, 1),
                }
            )

        return {
            "health": self._health.value,
            "last_health_check": self._last_health_check,
            "used_ram_gb": round(self.used_ram_gb, 2),
            "available_ram_gb": round(self.available_ram_gb, 2),
            "max_model_ram_gb": self.max_model_ram_gb,
            "loaded_models": loaded,
            "queue_size": self._inference_queue.qsize(),
            "is_running": self._is_running,
        }

    def get_model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        """Return combined config + runtime info for a specific model."""
        model_def = MODEL_DEFINITIONS.get(model_name)
        if not model_def:
            return None

        loaded_info = self._loaded_models.get(model_name)
        status = loaded_info.status.value if loaded_info else ModelStatus.NOT_LOADED.value

        return {
            "name": model_def.name,
            "ram_required_gb": model_def.ram_required_gb,
            "quantization": model_def.quantization,
            "roles": model_def.roles,
            "description": model_def.description,
            "status": status,
            "inference_count": loaded_info.inference_count if loaded_info else 0,
            "total_inference_seconds": round(
                loaded_info.total_inference_seconds, 1
            ) if loaded_info else 0,
        }

    def get_all_model_info(self) -> Dict[str, Dict[str, Any]]:
        """Return info for all known models."""
        return {
            name: self.get_model_info(name) or {}
            for name in MODEL_DEFINITIONS
        }
