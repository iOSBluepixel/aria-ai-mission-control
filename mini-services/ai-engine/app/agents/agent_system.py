"""
Agent System — Core Multi-Agent Orchestration
==============================================

Wraps CrewAI for multi-agent orchestration with Ollama, with full
graceful fallback to direct Ollama calls when CrewAI is unavailable.

Components:
    AgentExecutor     – wraps a single agent execution
    SwarmOrchestrator – manages multi-agent swarm execution
    get_swarm_orchestrator() – singleton accessor

Agent roles: architect, security, qa, devops, researcher, product, uiux, summarizer
Swarm modes: sequential, pipeline, collaborative
"""

from __future__ import annotations

import asyncio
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

# ---------------------------------------------------------------------------
# Try to import CrewAI — if unavailable we fall back to direct Ollama calls
# ---------------------------------------------------------------------------

CREWAI_AVAILABLE = False
try:
    from crewai import Agent as CrewAIAgent  # type: ignore[import-untyped]
    from crewai import Crew, Process, Task as CrewAITask  # type: ignore[import-untyped]

    CREWAI_AVAILABLE = True
except ImportError:
    CrewAIAgent = None  # type: ignore[assignment,misc]
    Crew = None  # type: ignore[assignment,misc]
    CrewAITask = None  # type: ignore[assignment,misc]
    Process = None  # type: ignore[assignment,misc]

# ---------------------------------------------------------------------------
# Internal imports
# ---------------------------------------------------------------------------

from app.config import AGENT_DEFINITIONS, ROLE_MODEL_MAP, config
from app.ollama_manager import OllamaManager, StreamChunk, GenerationResult
from app.prompts.agent_prompts import (
    AGENT_PROMPTS,
    get_agent_system_prompt,
    get_agent_tools,
    get_task_template,
)

logger = logging.getLogger("ai-engine.agent_system")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_ROLES = list(AGENT_DEFINITIONS.keys())
VALID_MODES = ("sequential", "pipeline", "collaborative")

# Color mapping per role (matches frontend AgentStatus colors)
ROLE_COLORS: Dict[str, str] = {
    "architect": "cyan",
    "security": "rose",
    "qa": "emerald",
    "devops": "amber",
    "researcher": "violet",
    "product": "cyan",
    "uiux": "violet",
    "summarizer": "emerald",
}


# ---------------------------------------------------------------------------
# Agent status enum (matches frontend)
# ---------------------------------------------------------------------------


class AgentStatus(str, Enum):
    """Status of a single agent within a swarm."""

    IDLE = "idle"
    THINKING = "thinking"
    WORKING = "working"
    COMPLETE = "complete"
    ERROR = "error"


# ---------------------------------------------------------------------------
# Swarm phase enum
# ---------------------------------------------------------------------------


class SwarmPhase(str, Enum):
    """Lifecycle phases of a swarm execution."""

    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    SYNTHESIZING = "synthesizing"
    COMPLETE = "complete"
    ERROR = "error"
    CANCELLED = "cancelled"


# ---------------------------------------------------------------------------
# Activity emission helpers
# ---------------------------------------------------------------------------

_activity_callbacks: List[Callable[[Dict[str, Any]], Coroutine]] = []


def register_activity_callback(
    cb: Callable[[Dict[str, Any]], Coroutine],
) -> None:
    """Register an async callback that receives agent activity events."""
    _activity_callbacks.append(cb)


async def _emit_activity(event: Dict[str, Any]) -> None:
    """Fire-and-forget emit to all registered activity callbacks."""
    for cb in _activity_callbacks:
        try:
            await cb(event)
        except Exception:
            logger.debug("Activity callback error", exc_info=True)


def _make_activity(
    agent: str,
    event_type: str,
    message: str,
    color: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a standard activity event dict."""
    event: Dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "timestamp": int(time.time() * 1000),
        "agent": agent,
        "type": event_type,
        "message": message,
        "color": color or "cyan",
    }
    if extra:
        event.update(extra)
    return event


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class AgentProgress:
    """Tracks the execution progress of a single agent."""

    role: str
    status: AgentStatus = AgentStatus.IDLE
    model: str = ""
    task: str = ""
    context: str = ""
    result: str = ""
    error: str = ""
    tokens_generated: int = 0
    tokens_prompt: int = 0
    start_time: float = 0.0
    end_time: float = 0.0
    progress_pct: float = 0.0  # 0–100 estimate

    @property
    def elapsed_seconds(self) -> float:
        end = self.end_time or time.time()
        return round(end - self.start_time, 2) if self.start_time else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "role": self.role,
            "status": self.status.value,
            "model": self.model,
            "task": self.task[:200] if self.task else "",
            "tokens_generated": self.tokens_generated,
            "tokens_prompt": self.tokens_prompt,
            "elapsed_seconds": self.elapsed_seconds,
            "progress_pct": round(self.progress_pct, 1),
            "error": self.error,
        }


@dataclass
class SwarmState:
    """Full state of a swarm execution."""

    mission: str = ""
    mode: str = "sequential"
    phase: SwarmPhase = SwarmPhase.IDLE
    agent_roles: List[str] = field(default_factory=list)
    agent_progress: Dict[str, AgentProgress] = field(default_factory=dict)
    shared_context: Dict[str, str] = field(default_factory=dict)
    synthesis: str = ""
    start_time: float = 0.0
    end_time: float = 0.0
    swarm_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "swarm_id": self.swarm_id,
            "mission": self.mission[:300] if self.mission else "",
            "mode": self.mode,
            "phase": self.phase.value,
            "agent_roles": self.agent_roles,
            "agents": {
                role: prog.to_dict()
                for role, prog in self.agent_progress.items()
            },
            "synthesis": self.synthesis[:500] if self.synthesis else "",
            "elapsed_seconds": round(
                (self.end_time or time.time()) - self.start_time, 2
            )
            if self.start_time
            else 0.0,
        }


# ---------------------------------------------------------------------------
# Stream chunk for agent-level streaming
# ---------------------------------------------------------------------------


@dataclass
class AgentStreamChunk:
    """Chunk yielded during streaming agent execution."""

    text: str
    agent_role: str
    agent_name: str
    progress_pct: float = 0.0
    tokens_generated: int = 0
    done: bool = False


# ---------------------------------------------------------------------------
# AgentExecutor — wraps a single agent execution
# ---------------------------------------------------------------------------


class AgentExecutor:
    """
    Executes a single agent task using Ollama (with CrewAI when available).

    For each execution the executor:
      1. Resolves the system prompt from ``app.prompts.agent_prompts``
      2. Resolves the model from ``app.config.ROLE_MODEL_MAP``
      3. Uses ``OllamaManager`` for inference (streaming or non-streaming)
      4. Tracks progress, tokens, timing
      5. Emits real-time thoughts via callbacks
    """

    def __init__(self, role: str, ollama_manager: Optional[OllamaManager] = None) -> None:
        if role not in VALID_ROLES:
            raise ValueError(f"Invalid agent role: {role!r}. Must be one of {VALID_ROLES}")

        self.role = role
        self._ollama: Optional[OllamaManager] = ollama_manager
        self._progress = AgentProgress(role=role)
        self._cancel_flag: bool = False

        # Agent metadata from config
        self._def = AGENT_DEFINITIONS.get(role, {})
        self._agent_name: str = self._def.get("name", role.upper())
        self._agent_color: str = ROLE_COLORS.get(role, "cyan")
        self._agent_icon: str = self._def.get("icon", "🤖")

        # Resolve model assignment
        model_map = ROLE_MODEL_MAP.get(role, {})
        self._primary_model: str = model_map.get("primary", "gemma2:2b")
        self._fallback_model: Optional[str] = model_map.get("fallback")

    # ---- properties --------------------------------------------------------

    @property
    def progress(self) -> AgentProgress:
        return self._progress

    @property
    def status(self) -> AgentStatus:
        return self._progress.status

    @property
    def agent_name(self) -> str:
        return self._agent_name

    # ---- OllamaManager accessor -------------------------------------------

    async def _get_ollama(self) -> OllamaManager:
        """Lazily obtain the OllamaManager singleton."""
        if self._ollama is None:
            self._ollama = await OllamaManager.get_instance()
        return self._ollama

    # ---- CrewAI agent creation (when available) ---------------------------

    def _create_crewai_agent(self) -> Optional[Any]:
        """
        Try to create a CrewAI Agent from our prompt definitions.
        Returns None if CrewAI is not available.
        """
        if not CREWAI_AVAILABLE or CrewAIAgent is None:
            return None

        try:
            prompt_data = AGENT_PROMPTS.get(self.role, {})
            tools_desc = prompt_data.get("tools", [])

            # Build tool descriptions string for the agent
            tool_names = [t.get("name", "") for t in tools_desc if t.get("name")]

            agent = CrewAIAgent(
                role=self._def.get("task", self.role),
                goal=f"You are {self._agent_name}, an elite AI agent. Follow your system prompt precisely.",
                backstory=get_agent_system_prompt(self.role),
                allow_delegation=False,
                verbose=False,
                llm=self._primary_model,
            )
            return agent
        except Exception as exc:
            logger.warning(
                "Failed to create CrewAI agent for %s: %s", self.role, exc
            )
            return None

    # ---- Build full prompt ------------------------------------------------

    def _build_prompt(self, task: str, context: str = "") -> Tuple[str, str]:
        """
        Build the system prompt and user prompt for the agent.

        Returns:
            (system_prompt, user_prompt)
        """
        system_prompt = get_agent_system_prompt(self.role)

        # If context is provided, prepend it
        parts: List[str] = []
        if context:
            parts.append(f"=== Context from Previous Agents ===\n{context}\n")
        parts.append(f"=== Task ===\n{task}")
        user_prompt = "\n".join(parts)

        return system_prompt, user_prompt

    # ---- Execute (non-streaming) ------------------------------------------

    async def execute(
        self,
        task: str,
        context: str = "",
    ) -> str:
        """
        Execute a single agent task and return the full result string.

        Falls back gracefully if Ollama or CrewAI is unavailable.
        """
        self._cancel_flag = False
        self._progress = AgentProgress(role=self.role)
        self._progress.task = task
        self._progress.context = context
        self._progress.start_time = time.time()
        self._progress.model = self._primary_model

        # Transition: idle → thinking
        self._set_status(AgentStatus.THINKING)
        await _emit_activity(
            _make_activity(
                agent=self._agent_name,
                event_type="thought",
                message=f"Received task, preparing analysis…",
                color=self._agent_color,
            )
        )

        if self._cancel_flag:
            self._set_status(AgentStatus.ERROR)
            self._progress.error = "Cancelled before execution"
            return ""

        try:
            # Try CrewAI path first
            if CREWAI_AVAILABLE and Crew is not None and CrewAITask is not None:
                result = await self._execute_via_crewai(task, context)
                if result is not None:
                    return result

            # Direct Ollama path (fallback or primary when CrewAI unavailable)
            return await self._execute_via_ollama(task, context)

        except Exception as exc:
            logger.error("Agent %s execution failed: %s", self.role, exc)
            self._set_status(AgentStatus.ERROR)
            self._progress.error = str(exc)
            await _emit_activity(
                _make_activity(
                    agent=self._agent_name,
                    event_type="system",
                    message=f"Execution failed: {exc}",
                    color=self._agent_color,
                )
            )
            return f"[Error] Agent {self._agent_name} failed: {exc}"

    # ---- Execute via CrewAI -----------------------------------------------

    async def _execute_via_crewai(self, task: str, context: str) -> Optional[str]:
        """Try to execute using CrewAI. Returns None on failure."""
        if not CREWAI_AVAILABLE:
            return None

        try:
            crewai_agent = self._create_crewai_agent()
            if crewai_agent is None:
                return None

            system_prompt, user_prompt = self._build_prompt(task, context)

            crewai_task = CrewAITask(
                description=user_prompt,
                agent=crewai_agent,
                expected_output="A comprehensive analysis following the agent's output format.",
            )

            crew = Crew(
                agents=[crewai_agent],
                tasks=[crewai_task],
                process=Process.sequential,
                verbose=False,
            )

            # Transition: thinking → working
            self._set_status(AgentStatus.WORKING)
            await _emit_activity(
                _make_activity(
                    agent=self._agent_name,
                    event_type="action",
                    message=f"Executing via CrewAI with model {self._primary_model}…",
                    color=self._agent_color,
                )
            )

            # CrewAI kickoff is synchronous; run in executor
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, crew.kickoff)

            result_str = str(result) if result else ""

            self._progress.result = result_str
            self._progress.tokens_generated = len(result_str.split())
            self._progress.end_time = time.time()
            self._progress.progress_pct = 100.0
            self._set_status(AgentStatus.COMPLETE)

            await _emit_activity(
                _make_activity(
                    agent=self._agent_name,
                    event_type="result",
                    message=f"Completed analysis ({self._progress.tokens_generated} tokens in {self._progress.elapsed_seconds}s)",
                    color=self._agent_color,
                )
            )

            return result_str

        except Exception as exc:
            logger.warning(
                "CrewAI execution failed for %s, falling back: %s",
                self.role,
                exc,
            )
            return None

    # ---- Execute via Ollama (direct) --------------------------------------

    async def _execute_via_ollama(self, task: str, context: str) -> str:
        """Execute using OllamaManager directly."""
        ollama = await self._get_ollama()
        system_prompt, user_prompt = self._build_prompt(task, context)

        # Transition: thinking → working
        self._set_status(AgentStatus.WORKING)
        await _emit_activity(
            _make_activity(
                agent=self._agent_name,
                event_type="action",
                message=f"Generating with model {self._primary_model}…",
                color=self._agent_color,
            )
        )

        if self._cancel_flag:
            self._set_status(AgentStatus.ERROR)
            self._progress.error = "Cancelled during execution"
            return ""

        try:
            result: GenerationResult = await ollama.generate(
                model=self._primary_model,
                prompt=user_prompt,
                system=system_prompt,
                role=self.role,
            )

            self._progress.result = result.text
            self._progress.tokens_generated = result.eval_count
            self._progress.tokens_prompt = result.prompt_eval_count
            self._progress.end_time = time.time()
            self._progress.progress_pct = 100.0
            self._set_status(AgentStatus.COMPLETE)

            await _emit_activity(
                _make_activity(
                    agent=self._agent_name,
                    event_type="result",
                    message=(
                        f"Completed analysis "
                        f"({self._progress.tokens_generated} tokens "
                        f"in {self._progress.elapsed_seconds}s)"
                    ),
                    color=self._agent_color,
                )
            )

            return result.text

        except Exception as exc:
            # Try fallback model
            if self._fallback_model and self._fallback_model != self._primary_model:
                logger.info(
                    "Trying fallback model %s for agent %s",
                    self._fallback_model,
                    self.role,
                )
                try:
                    result = await ollama.generate(
                        model=self._fallback_model,
                        prompt=user_prompt,
                        system=system_prompt,
                        role=self.role,
                    )
                    self._progress.model = self._fallback_model
                    self._progress.result = result.text
                    self._progress.tokens_generated = result.eval_count
                    self._progress.tokens_prompt = result.prompt_eval_count
                    self._progress.end_time = time.time()
                    self._progress.progress_pct = 100.0
                    self._set_status(AgentStatus.COMPLETE)

                    await _emit_activity(
                        _make_activity(
                            agent=self._agent_name,
                            event_type="result",
                            message=(
                                f"Completed with fallback model "
                                f"({self._progress.tokens_generated} tokens "
                                f"in {self._progress.elapsed_seconds}s)"
                            ),
                            color=self._agent_color,
                        )
                    )
                    return result.text
                except Exception as fallback_exc:
                    logger.error(
                        "Fallback model also failed for %s: %s",
                        self.role,
                        fallback_exc,
                    )

            self._set_status(AgentStatus.ERROR)
            self._progress.error = str(exc)
            self._progress.end_time = time.time()

            await _emit_activity(
                _make_activity(
                    agent=self._agent_name,
                    event_type="system",
                    message=f"Ollama execution failed: {exc}",
                    color=self._agent_color,
                )
            )

            return f"[Error] Agent {self._agent_name} failed: {exc}"

    # ---- Execute (streaming) ----------------------------------------------

    async def execute_stream(
        self,
        task: str,
        context: str = "",
    ) -> AsyncGenerator[AgentStreamChunk, None]:
        """
        Streaming execution: yields ``AgentStreamChunk`` objects as text
        arrives from Ollama.
        """
        self._cancel_flag = False
        self._progress = AgentProgress(role=self.role)
        self._progress.task = task
        self._progress.context = context
        self._progress.start_time = time.time()
        self._progress.model = self._primary_model

        self._set_status(AgentStatus.THINKING)
        await _emit_activity(
            _make_activity(
                agent=self._agent_name,
                event_type="thought",
                message="Received task, preparing analysis…",
                color=self._agent_color,
            )
        )

        if self._cancel_flag:
            self._set_status(AgentStatus.ERROR)
            self._progress.error = "Cancelled before streaming"
            yield AgentStreamChunk(
                text="",
                agent_role=self.role,
                agent_name=self._agent_name,
                done=True,
            )
            return

        # Transition: thinking → working
        self._set_status(AgentStatus.WORKING)
        await _emit_activity(
            _make_activity(
                agent=self._agent_name,
                event_type="action",
                message=f"Streaming with model {self._primary_model}…",
                color=self._agent_color,
            )
        )

        ollama = await self._get_ollama()
        system_prompt, user_prompt = self._build_prompt(task, context)

        collected_text = ""
        total_tokens = 0

        try:
            stream = ollama.generate_stream(
                model=self._primary_model,
                prompt=user_prompt,
                system=system_prompt,
                role=self.role,
            )

            async for chunk in stream:
                if self._cancel_flag:
                    await _emit_activity(
                        _make_activity(
                            agent=self._agent_name,
                            event_type="system",
                            message="Streaming cancelled by user",
                            color=self._agent_color,
                        )
                    )
                    break

                collected_text += chunk.text
                total_tokens = chunk.eval_count or len(collected_text.split())

                # Estimate progress: assume ~500 tokens total
                estimated_total = max(500, total_tokens + 100)
                progress_pct = min(95.0, (total_tokens / estimated_total) * 100)

                self._progress.tokens_generated = total_tokens
                self._progress.progress_pct = progress_pct

                yield AgentStreamChunk(
                    text=chunk.text,
                    agent_role=self.role,
                    agent_name=self._agent_name,
                    progress_pct=progress_pct,
                    tokens_generated=total_tokens,
                    done=chunk.done,
                )

                if chunk.done:
                    break

        except Exception as exc:
            logger.error("Streaming failed for %s: %s", self.role, exc)

            # Try fallback
            if self._fallback_model and self._fallback_model != self._primary_model:
                await _emit_activity(
                    _make_activity(
                        agent=self._agent_name,
                        event_type="system",
                        message=f"Switching to fallback model {self._fallback_model}…",
                        color=self._agent_color,
                    )
                )
                try:
                    self._progress.model = self._fallback_model
                    stream = ollama.generate_stream(
                        model=self._fallback_model,
                        prompt=user_prompt,
                        system=system_prompt,
                        role=self.role,
                    )
                    async for chunk in stream:
                        if self._cancel_flag:
                            break
                        collected_text += chunk.text
                        total_tokens = chunk.eval_count or len(collected_text.split())
                        progress_pct = min(95.0, (total_tokens / max(500, total_tokens + 100)) * 100)
                        self._progress.tokens_generated = total_tokens
                        self._progress.progress_pct = progress_pct
                        yield AgentStreamChunk(
                            text=chunk.text,
                            agent_role=self.role,
                            agent_name=self._agent_name,
                            progress_pct=progress_pct,
                            tokens_generated=total_tokens,
                            done=chunk.done,
                        )
                        if chunk.done:
                            break
                except Exception as fb_exc:
                    logger.error("Fallback streaming also failed: %s", fb_exc)
                    self._set_status(AgentStatus.ERROR)
                    self._progress.error = str(fb_exc)
                    yield AgentStreamChunk(
                        text=f"[Error] Streaming failed: {fb_exc}",
                        agent_role=self.role,
                        agent_name=self._agent_name,
                        done=True,
                    )
                    return
            else:
                self._set_status(AgentStatus.ERROR)
                self._progress.error = str(exc)
                yield AgentStreamChunk(
                    text=f"[Error] Streaming failed: {exc}",
                    agent_role=self.role,
                    agent_name=self._agent_name,
                    done=True,
                )
                return

        # Mark complete
        self._progress.result = collected_text
        self._progress.end_time = time.time()
        self._progress.progress_pct = 100.0
        self._set_status(AgentStatus.COMPLETE)

        await _emit_activity(
            _make_activity(
                agent=self._agent_name,
                event_type="result",
                message=(
                    f"Streaming complete "
                    f"({self._progress.tokens_generated} tokens "
                    f"in {self._progress.elapsed_seconds}s)"
                ),
                color=self._agent_color,
            )
        )

        # Yield final done chunk if not already sent
        yield AgentStreamChunk(
            text="",
            agent_role=self.role,
            agent_name=self._agent_name,
            progress_pct=100.0,
            tokens_generated=self._progress.tokens_generated,
            done=True,
        )

    # ---- Cancel -----------------------------------------------------------

    def cancel(self) -> None:
        """Request cancellation of the current execution."""
        self._cancel_flag = True
        logger.info("Cancellation requested for agent %s", self.role)

    # ---- Internal ---------------------------------------------------------

    def _set_status(self, status: AgentStatus) -> None:
        self._progress.status = status
        logger.debug("Agent %s status → %s", self.role, status.value)


# ---------------------------------------------------------------------------
# SwarmOrchestrator — manages multi-agent swarm execution
# ---------------------------------------------------------------------------


class SwarmOrchestrator:
    """
    Orchestrates multi-agent swarm execution across the 8 agent roles.

    Supports three swarm modes:
      - **sequential**: Agents run one after another
      - **pipeline**: Output of one agent feeds into the next
      - **collaborative**: Multiple agents work with shared context

    Lifecycle:
      1. Planning phase  – Break mission into agent tasks
      2. Execution phase – Run agents with progress tracking
      3. Synthesis phase – Combine results

    Emits real-time updates via activity callbacks (for WebSocket).
    """

    def __init__(self) -> None:
        self._state = SwarmState()
        self._executors: Dict[str, AgentExecutor] = {}
        self._cancel_flag: bool = False
        self._ollama: Optional[OllamaManager] = None
        self._lock = asyncio.Lock()
        self._is_running: bool = False

    # ---- Properties -------------------------------------------------------

    @property
    def state(self) -> SwarmState:
        return self._state

    @property
    def is_running(self) -> bool:
        return self._is_running

    # ---- OllamaManager accessor -------------------------------------------

    async def _get_ollama(self) -> OllamaManager:
        if self._ollama is None:
            self._ollama = await OllamaManager.get_instance()
        return self._ollama

    # ---- Execute single agent ---------------------------------------------

    async def execute_agent(
        self,
        role: str,
        task: str,
        context: str = "",
    ) -> str:
        """
        Execute a single agent by role.

        Args:
            role: Agent role key (architect, security, qa, etc.)
            task: Task description for the agent
            context: Optional context from previous agents

        Returns:
            The agent's output text
        """
        if role not in VALID_ROLES:
            raise ValueError(f"Invalid agent role: {role!r}")

        executor = AgentExecutor(role=role, ollama_manager=await self._get_ollama())
        self._executors[role] = executor

        await _emit_activity(
            _make_activity(
                agent=AGENT_DEFINITIONS.get(role, {}).get("name", role.upper()),
                event_type="system",
                message=f"Starting agent execution for role: {role}",
                color=ROLE_COLORS.get(role, "cyan"),
            )
        )

        result = await executor.execute(task=task, context=context)
        return result

    # ---- Execute single agent (streaming) ---------------------------------

    async def execute_agent_stream(
        self,
        role: str,
        task: str,
        context: str = "",
    ) -> AsyncGenerator[AgentStreamChunk, None]:
        """
        Execute a single agent with streaming output.

        Args:
            role: Agent role key
            task: Task description
            context: Optional context from previous agents

        Yields:
            AgentStreamChunk objects as they arrive
        """
        if role not in VALID_ROLES:
            raise ValueError(f"Invalid agent role: {role!r}")

        executor = AgentExecutor(role=role, ollama_manager=await self._get_ollama())
        self._executors[role] = executor

        async for chunk in executor.execute_stream(task=task, context=context):
            yield chunk

    # ---- Plan the swarm ---------------------------------------------------

    async def _plan_swarm(
        self,
        mission: str,
        agent_roles: List[str],
    ) -> Dict[str, str]:
        """
        Break the mission into per-agent tasks.

        Returns:
            Dict mapping role → task description
        """
        self._state.phase = SwarmPhase.PLANNING

        await _emit_activity(
            _make_activity(
                agent="ORCHESTRATOR",
                event_type="thought",
                message=f"Planning swarm for mission: {mission[:100]}…",
                color="cyan",
            )
        )

        # Use Ollama to break the mission into tasks for each agent
        ollama = await self._get_ollama()

        role_list = ", ".join(
            f"{r} ({AGENT_DEFINITIONS.get(r, {}).get('name', r)})"
            for r in agent_roles
        )

        planning_prompt = (
            "You are a mission planner for a multi-agent AI system. "
            "Break the following mission into specific tasks for each agent role.\n\n"
            f"Mission: {mission}\n\n"
            f"Available agents: {role_list}\n\n"
            "For each agent, provide a clear, specific task that contributes to the mission. "
            "Format your response as follows (one per line):\n"
            "ROLE: task description\n\n"
            "Example:\n"
            "architect: Design the system architecture for...\n"
            "security: Analyze security implications of...\n\n"
            "Provide tasks for ALL listed agents. Be specific and actionable."
        )

        try:
            result = await ollama.generate(
                model="gemma2:2b",  # Use lightweight model for planning
                prompt=planning_prompt,
                system="You are a mission planning assistant. Be concise and structured.",
            )

            # Parse the response into role → task mapping
            tasks: Dict[str, str] = {}
            for line in result.text.strip().split("\n"):
                line = line.strip()
                if not line:
                    continue
                # Try to parse "ROLE: task" format
                if ":" in line:
                    role_part, task_part = line.split(":", 1)
                    role_key = role_part.strip().lower()
                    # Match to valid roles
                    for valid_role in agent_roles:
                        if valid_role.startswith(role_key) or role_key.startswith(valid_role):
                            tasks[valid_role] = task_part.strip()
                            break

            # Fill in any missing roles with generic tasks
            for role in agent_roles:
                if role not in tasks:
                    agent_name = AGENT_DEFINITIONS.get(role, {}).get("name", role)
                    tasks[role] = (
                        f"Analyze the following mission from your perspective as {agent_name}: {mission}"
                    )

            await _emit_activity(
                _make_activity(
                    agent="ORCHESTRATOR",
                    event_type="action",
                    message=f"Planned {len(tasks)} agent tasks for mission",
                    color="cyan",
                )
            )

            return tasks

        except Exception as exc:
            logger.warning("Planning failed, using default tasks: %s", exc)

            # Fallback: assign generic tasks to each agent
            tasks = {}
            for role in agent_roles:
                agent_name = AGENT_DEFINITIONS.get(role, {}).get("name", role)
                tasks[role] = (
                    f"Analyze the following mission from your perspective as {agent_name}: {mission}"
                )

            await _emit_activity(
                _make_activity(
                    agent="ORCHESTRATOR",
                    event_type="system",
                    message="Using default task assignments (planning model unavailable)",
                    color="amber",
                )
            )

            return tasks

    # ---- Synthesize results -----------------------------------------------

    async def _synthesize_results(
        self,
        mission: str,
        results: Dict[str, str],
    ) -> str:
        """
        Combine agent results into a coherent synthesis.
        """
        self._state.phase = SwarmPhase.SYNTHESIZING

        await _emit_activity(
            _make_activity(
                agent="ORCHESTRATOR",
                event_type="thought",
                message="Synthesizing results from all agents…",
                color="cyan",
            )
        )

        ollama = await self._get_ollama()

        # Build context with all agent results
        context_parts: List[str] = []
        for role, result_text in results.items():
            agent_name = AGENT_DEFINITIONS.get(role, {}).get("name", role.upper())
            context_parts.append(f"=== {agent_name} ({role}) ===\n{result_text}\n")

        full_context = "\n".join(context_parts)

        synthesis_prompt = (
            "You are a synthesis engine. Combine the following agent analyses into a "
            "coherent, comprehensive summary that addresses the original mission.\n\n"
            f"Original Mission: {mission}\n\n"
            f"Agent Results:\n{full_context}\n\n"
            "Provide a well-structured synthesis that:\n"
            "1. Summarizes key findings from each agent\n"
            "2. Identifies cross-cutting themes and agreements\n"
            "3. Highlights any contradictions or tensions\n"
            "4. Provides prioritized, actionable recommendations\n"
            "5. Notes any risks or open questions"
        )

        try:
            result = await ollama.generate(
                model="gemma2:2b",
                prompt=synthesis_prompt,
                system="You are a professional synthesis engine. Be comprehensive but concise.",
            )

            await _emit_activity(
                _make_activity(
                    agent="ORCHESTRATOR",
                    event_type="result",
                    message="Synthesis complete",
                    color="cyan",
                )
            )

            return result.text

        except Exception as exc:
            logger.error("Synthesis failed: %s", exc)

            # Fallback: concatenate results
            parts: List[str] = []
            for role, text in results.items():
                agent_name = AGENT_DEFINITIONS.get(role, {}).get("name", role.upper())
                parts.append(f"## {agent_name}\n{text}")

            await _emit_activity(
                _make_activity(
                    agent="ORCHESTRATOR",
                    event_type="system",
                    message="Synthesis model unavailable, concatenating results",
                    color="amber",
                )
            )

            return "\n\n---\n\n".join(parts)

    # ---- Launch swarm (sequential) ----------------------------------------

    async def _launch_sequential(
        self,
        tasks: Dict[str, str],
    ) -> Dict[str, str]:
        """Execute agents one after another."""
        results: Dict[str, str] = {}

        for i, (role, task) in enumerate(tasks.items()):
            if self._cancel_flag:
                break

            agent_name = AGENT_DEFINITIONS.get(role, {}).get("name", role.upper())

            await _emit_activity(
                _make_activity(
                    agent=agent_name,
                    event_type="system",
                    message=f"Agent {i + 1}/{len(tasks)} starting…",
                    color=ROLE_COLORS.get(role, "cyan"),
                    extra={"swarm_progress": round((i / len(tasks)) * 100, 1)},
                )
            )

            try:
                executor = AgentExecutor(
                    role=role, ollama_manager=await self._get_ollama()
                )
                self._executors[role] = executor
                self._state.agent_progress[role] = executor.progress

                result = await executor.execute(task=task)
                results[role] = result

            except Exception as exc:
                logger.error("Agent %s failed in sequential mode: %s", role, exc)
                results[role] = f"[Error] {exc}"

        return results

    # ---- Launch swarm (pipeline) ------------------------------------------

    async def _launch_pipeline(
        self,
        tasks: Dict[str, str],
    ) -> Dict[str, str]:
        """Execute agents in pipeline: output of one feeds into the next."""
        results: Dict[str, str] = {}
        context = ""

        for i, (role, task) in enumerate(tasks.items()):
            if self._cancel_flag:
                break

            agent_name = AGENT_DEFINITIONS.get(role, {}).get("name", role.upper())

            await _emit_activity(
                _make_activity(
                    agent=agent_name,
                    event_type="communication",
                    message=f"Pipeline stage {i + 1}/{len(tasks)} — processing with prior context…",
                    color=ROLE_COLORS.get(role, "cyan"),
                    extra={"swarm_progress": round((i / len(tasks)) * 100, 1)},
                )
            )

            try:
                executor = AgentExecutor(
                    role=role, ollama_manager=await self._get_ollama()
                )
                self._executors[role] = executor
                self._state.agent_progress[role] = executor.progress

                # Feed previous agent's output as context
                result = await executor.execute(task=task, context=context)
                results[role] = result

                # Build context for next agent
                context += f"\n[{agent_name}]: {result}\n"

            except Exception as exc:
                logger.error("Agent %s failed in pipeline mode: %s", role, exc)
                results[role] = f"[Error] {exc}"

        return results

    # ---- Launch swarm (collaborative) -------------------------------------

    async def _launch_collaborative(
        self,
        tasks: Dict[str, str],
    ) -> Dict[str, str]:
        """
        Execute agents in collaborative mode with shared context.
        Agents run sequentially but all share a growing context pool.
        """
        results: Dict[str, str] = {}
        shared_context_parts: List[str] = []

        await _emit_activity(
            _make_activity(
                agent="ORCHESTRATOR",
                event_type="action",
                message="Starting collaborative swarm — agents will share context",
                color="cyan",
            )
        )

        # First pass: all agents work on their tasks with initial context
        for i, (role, task) in enumerate(tasks.items()):
            if self._cancel_flag:
                break

            agent_name = AGENT_DEFINITIONS.get(role, {}).get("name", role.upper())

            # Build shared context from previous results
            shared_ctx = "\n".join(shared_context_parts) if shared_context_parts else ""

            await _emit_activity(
                _make_activity(
                    agent=agent_name,
                    event_type="communication",
                    message=f"Collaborative round 1 — agent {i + 1}/{len(tasks)} with shared context",
                    color=ROLE_COLORS.get(role, "cyan"),
                )
            )

            try:
                executor = AgentExecutor(
                    role=role, ollama_manager=await self._get_ollama()
                )
                self._executors[role] = executor
                self._state.agent_progress[role] = executor.progress

                result = await executor.execute(task=task, context=shared_ctx)
                results[role] = result

                # Add to shared context
                shared_context_parts.append(f"[{agent_name}]: {result}")

            except Exception as exc:
                logger.error(
                    "Agent %s failed in collaborative mode: %s", role, exc
                )
                results[role] = f"[Error] {exc}"

        # Store shared context
        self._state.shared_context = {
            role: results.get(role, "") for role in tasks
        }

        return results

    # ---- Launch swarm (main entry point) ----------------------------------

    async def launch_swarm(
        self,
        mission: str,
        mode: str = "sequential",
        agent_roles: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Launch a multi-agent swarm to execute a mission.

        Args:
            mission: High-level task description
            mode: Swarm execution mode (sequential, pipeline, collaborative)
            agent_roles: List of agent roles to include (default: all)

        Returns:
            Dict with swarm results, synthesis, and metadata
        """
        # Validate mode
        if mode not in VALID_MODES:
            raise ValueError(f"Invalid swarm mode: {mode!r}. Must be one of {VALID_MODES}")

        # Validate and default agent roles
        if agent_roles is None:
            agent_roles = list(VALID_ROLES)
        else:
            invalid = [r for r in agent_roles if r not in VALID_ROLES]
            if invalid:
                raise ValueError(f"Invalid agent roles: {invalid}")

        # Prevent concurrent swarm launches
        async with self._lock:
            if self._is_running:
                raise RuntimeError("A swarm is already running. Cancel it first.")

            self._is_running = True
            self._cancel_flag = False

        # Initialize state
        swarm_id = str(uuid.uuid4())[:8]
        self._state = SwarmState(
            swarm_id=swarm_id,
            mission=mission,
            mode=mode,
            agent_roles=agent_roles,
            start_time=time.time(),
        )

        # Initialize agent progress trackers
        for role in agent_roles:
            self._state.agent_progress[role] = AgentProgress(role=role)

        await _emit_activity(
            _make_activity(
                agent="ORCHESTRATOR",
                event_type="system",
                message=f"Swarm {swarm_id} launched — mode: {mode}, agents: {len(agent_roles)}",
                color="cyan",
                extra={
                    "swarm_id": swarm_id,
                    "mode": mode,
                    "agent_count": len(agent_roles),
                },
            )
        )

        try:
            # ---- Phase 1: Planning ----
            tasks = await self._plan_swarm(mission, agent_roles)

            if self._cancel_flag:
                self._state.phase = SwarmPhase.CANCELLED
                self._is_running = False
                return self._build_swarm_result(cancelled=True)

            # ---- Phase 2: Execution ----
            self._state.phase = SwarmPhase.EXECUTING

            if mode == "sequential":
                results = await self._launch_sequential(tasks)
            elif mode == "pipeline":
                results = await self._launch_pipeline(tasks)
            elif mode == "collaborative":
                results = await self._launch_collaborative(tasks)
            else:
                results = await self._launch_sequential(tasks)

            if self._cancel_flag:
                self._state.phase = SwarmPhase.CANCELLED
                self._is_running = False
                return self._build_swarm_result(cancelled=True)

            # ---- Phase 3: Synthesis ----
            synthesis = await self._synthesize_results(mission, results)
            self._state.synthesis = synthesis

            self._state.phase = SwarmPhase.COMPLETE
            self._state.end_time = time.time()

            await _emit_activity(
                _make_activity(
                    agent="ORCHESTRATOR",
                    event_type="result",
                    message=(
                        f"Swarm {swarm_id} complete — "
                        f"{len(results)} agents, "
                        f"{self._state.to_dict()['elapsed_seconds']}s"
                    ),
                    color="cyan",
                    extra={"swarm_id": swarm_id},
                )
            )

            self._is_running = False
            return self._build_swarm_result()

        except Exception as exc:
            logger.error("Swarm %s failed: %s", swarm_id, exc)
            self._state.phase = SwarmPhase.ERROR
            self._state.end_time = time.time()
            self._is_running = False

            await _emit_activity(
                _make_activity(
                    agent="ORCHESTRATOR",
                    event_type="system",
                    message=f"Swarm {swarm_id} failed: {exc}",
                    color="rose",
                )
            )

            return self._build_swarm_result(error=str(exc))

    # ---- Build swarm result -----------------------------------------------

    def _build_swarm_result(
        self,
        cancelled: bool = False,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build the return dict for launch_swarm."""
        agent_results: Dict[str, str] = {}
        for role, prog in self._state.agent_progress.items():
            agent_results[role] = prog.result or prog.error

        result: Dict[str, Any] = {
            "swarm_id": self._state.swarm_id,
            "mission": self._state.mission,
            "mode": self._state.mode,
            "phase": self._state.phase.value,
            "agent_results": agent_results,
            "synthesis": self._state.synthesis,
            "agent_progress": {
                role: prog.to_dict()
                for role, prog in self._state.agent_progress.items()
            },
            "elapsed_seconds": self._state.to_dict().get("elapsed_seconds", 0),
            "crewai_used": CREWAI_AVAILABLE,
            "cancelled": cancelled,
        }

        if error:
            result["error"] = error

        return result

    # ---- Get swarm status -------------------------------------------------

    def get_swarm_status(self) -> Dict[str, Any]:
        """
        Return current swarm state as a dict.

        Includes phase, agent statuses, progress, and timing.
        """
        return self._state.to_dict()

    # ---- Cancel swarm -----------------------------------------------------

    async def cancel_swarm(self) -> Dict[str, Any]:
        """
        Cancel the currently running swarm.

        Returns the state at the time of cancellation.
        """
        if not self._is_running:
            return {
                "status": "no_swarm_running",
                "phase": self._state.phase.value,
            }

        self._cancel_flag = True

        # Cancel all running agents
        for role, executor in self._executors.items():
            executor.cancel()

        self._state.phase = SwarmPhase.CANCELLED
        self._state.end_time = time.time()

        await _emit_activity(
            _make_activity(
                agent="ORCHESTRATOR",
                event_type="system",
                message=f"Swarm {self._state.swarm_id} cancelled by user",
                color="rose",
            )
        )

        self._is_running = False

        return {
            "status": "cancelled",
            "swarm_id": self._state.swarm_id,
            "phase": self._state.phase.value,
            "elapsed_seconds": self._state.to_dict().get("elapsed_seconds", 0),
        }

    # ---- Get individual agent status --------------------------------------

    def get_agent_status(self, role: str) -> Dict[str, Any]:
        """
        Return the status of a specific agent.

        Args:
            role: Agent role key

        Returns:
            Dict with agent status, progress, and result info
        """
        if role not in VALID_ROLES:
            return {"error": f"Invalid role: {role!r}"}

        # Check active executor first
        executor = self._executors.get(role)
        if executor:
            return executor.progress.to_dict()

        # Check swarm state
        progress = self._state.agent_progress.get(role)
        if progress:
            return progress.to_dict()

        # Agent not yet used
        return {
            "role": role,
            "status": AgentStatus.IDLE.value,
            "model": ROLE_MODEL_MAP.get(role, {}).get("primary", "unknown"),
            "name": AGENT_DEFINITIONS.get(role, {}).get("name", role.upper()),
        }

    # ---- Reset ------------------------------------------------------------

    def reset(self) -> None:
        """Reset the orchestrator to a clean state."""
        self._state = SwarmState()
        self._executors.clear()
        self._cancel_flag = False
        self._is_running = False


# ---------------------------------------------------------------------------
# Singleton accessor
# ---------------------------------------------------------------------------

_swarm_orchestrator: Optional[SwarmOrchestrator] = None
_singleton_lock = asyncio.Lock()


async def get_swarm_orchestrator() -> SwarmOrchestrator:
    """
    Return (and lazily create) the global SwarmOrchestrator singleton.
    """
    global _swarm_orchestrator
    if _swarm_orchestrator is None:
        async with _singleton_lock:
            if _swarm_orchestrator is None:
                _swarm_orchestrator = SwarmOrchestrator()
                logger.info("SwarmOrchestrator singleton created")
    return _swarm_orchestrator


def get_swarm_orchestrator_sync() -> Optional[SwarmOrchestrator]:
    """Synchronous accessor – returns None if not yet initialised."""
    return _swarm_orchestrator
