"""
AI Mission Control Engine - System Monitor
Collects real-time hardware metrics and model performance data for the monitoring dashboard.
"""

import asyncio
import logging
import platform
import subprocess
import time
from collections import defaultdict
from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Dict, List, Optional

import psutil

from app.config import MODEL_DEFINITIONS, config

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data containers
# ---------------------------------------------------------------------------

@dataclass
class InferenceRecord:
    """A single inference measurement."""
    model: str
    tokens: int
    latency: float  # seconds
    timestamp: float = field(default_factory=time.time)

    @property
    def tokens_per_second(self) -> float:
        if self.latency <= 0:
            return 0.0
        return self.tokens / self.latency


@dataclass
class ModelLoadRecord:
    """Track model load/unload timing."""
    model: str
    action: str  # "load" or "unload"
    duration: float  # seconds
    timestamp: float = field(default_factory=time.time)


# ---------------------------------------------------------------------------
# SystemMonitor singleton
# ---------------------------------------------------------------------------

class SystemMonitor:
    """
    Singleton that collects system-level metrics via psutil and tracks
    per-model inference performance.  All heavy I/O is wrapped in
    ``asyncio.get_event_loop().run_in_executor`` so callers never block
    the event loop.
    """

    _instance: Optional["SystemMonitor"] = None
    _lock = Lock()

    # ---- singleton accessor ------------------------------------------------

    @classmethod
    def get_instance(cls) -> "SystemMonitor":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # ---- constructor -------------------------------------------------------

    def __init__(self) -> None:
        # Guard against accidental direct construction
        if SystemMonitor._instance is not None:
            raise RuntimeError("Use SystemMonitor.get_instance()")

        # Background loop control
        self._monitoring: bool = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._interval: float = 2.0  # seconds

        # Cached system snapshot (refreshed by the background loop)
        self._last_system_metrics: Dict[str, Any] = {}

        # Inference tracking
        self._inference_records: List[InferenceRecord] = []
        self._max_records: int = 1000  # keep last N to bound memory

        # Model load/unload tracking
        self._model_load_records: List[ModelLoadRecord] = []

        # Per-model rolling stats
        self._model_total_tokens: Dict[str, int] = defaultdict(int)
        self._model_total_latency: Dict[str, float] = defaultdict(float)
        self._model_inference_count: Dict[str, int] = defaultdict(int)

        # Currently loaded models (populated externally or via Ollama health)
        self._active_models: List[str] = []

        # Inference queue length (set externally by the orchestration layer)
        self._inference_queue_length: int = 0

        # Hardware info (static, computed once)
        self._hardware_info: Dict[str, str] = self._detect_hardware()

    # -----------------------------------------------------------------------
    # Hardware detection helpers
    # -----------------------------------------------------------------------

    @staticmethod
    def _detect_hardware() -> Dict[str, str]:
        """Detect Apple Silicon / generic hardware details."""
        hw: Dict[str, str] = {}

        machine = platform.machine()
        processor = platform.processor()
        sys_name = platform.system()

        if sys_name == "Darwin" and machine == "arm64":
            # Apple Silicon Mac
            try:
                chip_name = subprocess.check_output(
                    ["sysctl", "-n", "machdep.cpu.brand_string"],
                    timeout=2,
                    stderr=subprocess.DEVNULL,
                ).decode().strip()
            except Exception:
                chip_name = "Apple Silicon"

            ram_gb = psutil.virtual_memory().total / (1024 ** 3)
            hw["gpu"] = f"{chip_name} GPU"
            hw["ram"] = f"{ram_gb:.0f} GB Unified"
            hw["neuralEngine"] = "Active"
            hw["storage"] = SystemMonitor._disk_label()
        else:
            # Generic Linux / other
            ram_gb = psutil.virtual_memory().total / (1024 ** 3)
            hw["gpu"] = processor or "Unknown GPU"
            hw["ram"] = f"{ram_gb:.0f} GB"
            hw["neuralEngine"] = "Inactive"
            hw["storage"] = SystemMonitor._disk_label()

        return hw

    @staticmethod
    def _disk_label() -> str:
        """Human-readable total disk size."""
        try:
            usage = psutil.disk_usage("/")
            total_gb = usage.total / (1024 ** 3)
            if total_gb >= 1000:
                return f"{total_gb / 1024:.1f} TB SSD"
            return f"{total_gb:.0f} GB SSD"
        except Exception:
            return "Unknown"

    # -----------------------------------------------------------------------
    # Public API – system metrics
    # -----------------------------------------------------------------------

    async def get_system_metrics(self) -> Dict[str, Any]:
        """
        Return a dict with all system-level stats.  The heavy psutil
        calls are off-loaded to a thread so the event loop is not blocked.
        """
        loop = asyncio.get_event_loop()
        metrics = await loop.run_in_executor(None, self._collect_system_metrics)
        self._last_system_metrics = metrics
        return metrics

    def _collect_system_metrics(self) -> Dict[str, Any]:
        """Blocking helper – runs in a thread pool."""
        # CPU ----------------------------------------------------------------
        cpu_percent_per_core = psutil.cpu_percent(interval=0.3, percpu=True)
        cpu_overall = psutil.cpu_percent(interval=0.0)  # non-blocking since we just sampled

        # If overall is 0.0 (first call), compute from per-core
        if cpu_overall == 0.0 and cpu_percent_per_core:
            cpu_overall = sum(cpu_percent_per_core) / len(cpu_percent_per_core)

        # RAM ----------------------------------------------------------------
        ram = psutil.virtual_memory()
        ram_total_gb = ram.total / (1024 ** 3)
        ram_used_gb = ram.used / (1024 ** 3)
        ram_available_gb = ram.available / (1024 ** 3)

        # Disk ---------------------------------------------------------------
        disk = psutil.disk_usage("/")
        disk_total_gb = disk.total / (1024 ** 3)
        disk_used_gb = disk.used / (1024 ** 3)
        disk_available_gb = disk.free / (1024 ** 3)

        # Network I/O --------------------------------------------------------
        net = psutil.net_io_counters()
        net_stats = {
            "bytesSent": net.bytes_sent,
            "bytesRecv": net.bytes_recv,
            "packetsSent": net.packets_sent,
            "packetsRecv": net.packets_recv,
            "errIn": net.errin,
            "errOut": net.errout,
            "dropIn": net.dropin,
            "dropOut": net.dropout,
        }

        # Ollama process info ------------------------------------------------
        ollama_procs = self._find_ollama_processes()

        # Approximate GPU usage ----------------------------------------------
        # On Apple Silicon the GPU shares the SoC; we approximate GPU usage
        # from the weighted CPU of the Ollama helper process + a base factor.
        gpu_approx = self._approximate_gpu_usage(ollama_procs)

        return {
            "cpuUsage": round(cpu_overall, 1),
            "cpuPerCore": [round(c, 1) for c in cpu_percent_per_core],
            "cpuCount": psutil.cpu_count(logical=True),
            "cpuCountPhysical": psutil.cpu_count(logical=False),
            "ramUsage": round(ram.percent, 1),
            "ramTotal": round(ram_total_gb, 2),
            "ramUsed": round(ram_used_gb, 2),
            "ramAvailable": round(ram_available_gb, 2),
            "diskTotal": round(disk_total_gb, 2),
            "diskUsed": round(disk_used_gb, 2),
            "diskAvailable": round(disk_available_gb, 2),
            "diskPercent": round(disk.percent, 1),
            "gpuUsage": round(gpu_approx, 1),
            "networkIO": net_stats,
            "ollamaProcesses": ollama_procs,
            "hardware": self._hardware_info,
        }

    # -----------------------------------------------------------------------
    # Ollama process helpers
    # -----------------------------------------------------------------------

    @staticmethod
    def _find_ollama_processes() -> List[Dict[str, Any]]:
        """Return a list of dicts describing Ollama-related processes."""
        procs: List[Dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "cmdline", "cpu_percent", "memory_info"]):
            try:
                name = proc.info.get("name", "") or ""
                cmdline = proc.info.get("cmdline", []) or []
                if "ollama" in name.lower() or any("ollama" in str(c).lower() for c in cmdline):
                    mem = proc.info.get("memory_info")
                    procs.append({
                        "pid": proc.info["pid"],
                        "name": name,
                        "cmdline": " ".join(cmdline[:5]),  # first 5 args only
                        "cpuPercent": proc.info.get("cpu_percent", 0.0),
                        "memoryMB": round(mem.rss / (1024 ** 2), 1) if mem else 0.0,
                    })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return procs

    @staticmethod
    def _approximate_gpu_usage(ollama_procs: List[Dict[str, Any]]) -> float:
        """
        Approximate GPU utilisation.

        Apple Silicon does not expose a standard GPU usage counter via
        psutil.  We proxy it by:
          1. Taking the CPU % of known Ollama processes (which use the
             Neural Engine / GPU heavily during inference).
          2. Adding a base idle factor proportional to total RAM usage
             (the GPU fabric shares the memory bus).
        """
        base_factor = psutil.virtual_memory().percent * 0.15  # 0-15 %
        ollama_cpu = sum(p.get("cpuPercent", 0.0) for p in ollama_procs)
        # Clamp to 0-100
        approx = min(base_factor + ollama_cpu * 0.6, 100.0)
        return max(approx, 0.0)

    # -----------------------------------------------------------------------
    # Public API – model metrics
    # -----------------------------------------------------------------------

    async def get_model_metrics(self) -> Dict[str, Any]:
        """Return model performance statistics."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._collect_model_metrics)

    def _collect_model_metrics(self) -> Dict[str, Any]:
        # Aggregate tokens-per-second across all models
        all_tps: List[float] = []
        model_details: Dict[str, Dict[str, Any]] = {}

        for model_name in self._model_total_tokens:
            count = self._model_inference_count[model_name]
            total_toks = self._model_total_tokens[model_name]
            total_lat = self._model_total_latency[model_name]
            avg_lat = total_lat / count if count else 0.0
            tps = total_toks / total_lat if total_lat > 0 else 0.0
            all_tps.append(tps)

            model_details[model_name] = {
                "totalTokens": total_toks,
                "inferenceCount": count,
                "avgLatency": round(avg_lat, 4),
                "tokensPerSecond": round(tps, 2),
            }

        overall_tps = sum(all_tps) / len(all_tps) if all_tps else 0.0
        overall_avg_lat = (
            sum(self._model_total_latency.values())
            / sum(self._model_inference_count.values())
            if sum(self._model_inference_count.values()) > 0
            else 0.0
        )

        return {
            "activeModels": len(self._active_models),
            "activeModelNames": list(self._active_models),
            "totalTokens": sum(self._model_total_tokens.values()),
            "tokensPerSecond": round(overall_tps, 2),
            "avgLatency": round(overall_avg_lat, 4),
            "inferenceQueue": self._inference_queue_length,
            "models": model_details,
            "loadUnloadHistory": [
                {
                    "model": r.model,
                    "action": r.action,
                    "duration": round(r.duration, 3),
                    "timestamp": r.timestamp,
                }
                for r in self._model_load_records[-50:]  # last 50
            ],
        }

    # -----------------------------------------------------------------------
    # Public API – combined dashboard data
    # -----------------------------------------------------------------------

    async def get_dashboard_data(self) -> Dict[str, Any]:
        """
        Return the combined system + model metrics dict that the
        frontend monitoring dashboard expects.
        """
        sys_metrics = await self.get_system_metrics()
        model_metrics = await self.get_model_metrics()

        # Merge into the shape the frontend requires
        dashboard: Dict[str, Any] = {
            "gpuUsage": sys_metrics["gpuUsage"],
            "cpuUsage": sys_metrics["cpuUsage"],
            "ramUsage": sys_metrics["ramUsage"],
            "ramTotal": sys_metrics["ramTotal"],
            "ramUsed": sys_metrics["ramUsed"],
            "ramAvailable": sys_metrics["ramAvailable"],
            "diskTotal": sys_metrics["diskTotal"],
            "diskUsed": sys_metrics["diskUsed"],
            "activeModels": model_metrics["activeModels"],
            "totalTokens": model_metrics["totalTokens"],
            "inferenceQueue": model_metrics["inferenceQueue"],
            "tokensPerSecond": model_metrics["tokensPerSecond"],
            "avgLatency": model_metrics["avgLatency"],
            "hardware": sys_metrics["hardware"],
            # Extended data (useful for detail panels)
            "_extended": {
                "cpuPerCore": sys_metrics["cpuPerCore"],
                "cpuCount": sys_metrics["cpuCount"],
                "diskAvailable": sys_metrics["diskAvailable"],
                "diskPercent": sys_metrics["diskPercent"],
                "networkIO": sys_metrics["networkIO"],
                "ollamaProcesses": sys_metrics["ollamaProcesses"],
                "activeModelNames": model_metrics["activeModelNames"],
                "models": model_metrics["models"],
                "loadUnloadHistory": model_metrics["loadUnloadHistory"],
            },
        }
        return dashboard

    # -----------------------------------------------------------------------
    # Public API – recording inference / model events
    # -----------------------------------------------------------------------

    def record_inference(self, model: str, tokens: int, latency: float) -> None:
        """
        Record a single inference event.  This is cheap enough to call
        synchronously; it only updates in-memory counters.
        """
        record = InferenceRecord(model=model, tokens=tokens, latency=latency)
        self._inference_records.append(record)

        # Trim to bounded size
        if len(self._inference_records) > self._max_records:
            self._inference_records = self._inference_records[-self._max_records:]

        # Update rolling aggregates
        self._model_total_tokens[model] += tokens
        self._model_total_latency[model] += latency
        self._model_inference_count[model] += 1

        logger.debug(
            "Recorded inference: model=%s tokens=%d latency=%.3fs tps=%.1f",
            model, tokens, latency, record.tokens_per_second,
        )

    def record_model_load(self, model: str, duration: float) -> None:
        """Record a model load event."""
        self._model_load_records.append(
            ModelLoadRecord(model=model, action="load", duration=duration)
        )
        if model not in self._active_models:
            self._active_models.append(model)
        logger.info("Model loaded: %s (%.2fs)", model, duration)

    def record_model_unload(self, model: str, duration: float) -> None:
        """Record a model unload event."""
        self._model_load_records.append(
            ModelLoadRecord(model=model, action="unload", duration=duration)
        )
        if model in self._active_models:
            self._active_models.remove(model)
        logger.info("Model unloaded: %s (%.2fs)", model, duration)

    def set_inference_queue_length(self, length: int) -> None:
        """Update the current inference queue length (called by orchestration)."""
        self._inference_queue_length = max(0, length)

    def set_active_models(self, models: List[str]) -> None:
        """Override the active model list (e.g. after querying Ollama)."""
        self._active_models = list(models)

    # -----------------------------------------------------------------------
    # Background monitoring loop
    # -----------------------------------------------------------------------

    async def start_monitoring(self, interval: float = 2.0) -> None:
        """
        Start the background monitoring loop that periodically refreshes
        cached system metrics.  Safe to call multiple times; a running
        loop will be stopped and restarted with the new interval.
        """
        if self._monitoring:
            await self.stop_monitoring()

        self._interval = max(0.5, interval)
        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop())
        logger.info("System monitoring started (interval=%.1fs)", self._interval)

    async def stop_monitoring(self) -> None:
        """Stop the background monitoring loop."""
        self._monitoring = False
        if self._monitor_task is not None:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
            self._monitor_task = None
        logger.info("System monitoring stopped")

    async def _monitor_loop(self) -> None:
        """Internal loop – collects metrics at the configured interval."""
        try:
            while self._monitoring:
                try:
                    await self.get_system_metrics()
                except Exception as exc:
                    logger.warning("Monitor tick failed: %s", exc)
                await asyncio.sleep(self._interval)
        except asyncio.CancelledError:
            pass

    # -----------------------------------------------------------------------
    # Utility helpers
    # -----------------------------------------------------------------------

    @property
    def is_monitoring(self) -> bool:
        return self._monitoring

    def get_recent_inferences(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Return the most recent inference records as plain dicts."""
        records = self._inference_records[-limit:]
        return [
            {
                "model": r.model,
                "tokens": r.tokens,
                "latency": round(r.latency, 4),
                "tokensPerSecond": round(r.tokens_per_second, 2),
                "timestamp": r.timestamp,
            }
            for r in reversed(records)  # newest first
        ]

    def reset_metrics(self) -> None:
        """Clear all accumulated metrics (useful for testing)."""
        self._inference_records.clear()
        self._model_load_records.clear()
        self._model_total_tokens.clear()
        self._model_total_latency.clear()
        self._model_inference_count.clear()
        self._inference_queue_length = 0
        logger.info("All monitoring metrics have been reset")


# ---------------------------------------------------------------------------
# Convenience accessor
# ---------------------------------------------------------------------------

def get_system_monitor() -> SystemMonitor:
    """Module-level shortcut to obtain the singleton SystemMonitor."""
    return SystemMonitor.get_instance()
