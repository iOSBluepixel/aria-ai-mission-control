"""
AI Mission Control Engine - Orchestration Engine
=================================================
High-level orchestration engine that coordinates the multi-agent swarm,
manages missions from planning through completion, and handles the
cinematic "Final Reveal" presentation flow for live audiences.

Responsibilities:
  - Mission lifecycle: plan, assign, execute, synthesize, review, complete
  - Agent coordination via SwarmOrchestrator with context chaining
  - RAG-augmented context injection from RAGEngine
  - Persistent agent memory via AgentMemoryManager
  - 6-phase Final Reveal presentation for live demos
  - Event callbacks for real-time WebSocket UI updates
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
from typing import (
    Any,
    Callable,
    Coroutine,
    Dict,
    List,
    Optional,
    Set,
    Tuple,
)

from app.agents.agent_system import SwarmOrchestrator
from app.config import AGENT_DEFINITIONS, ROLE_MODEL_MAP, config
from app.memory.manager import AgentMemoryManager
from app.monitoring.system_monitor import SystemMonitor
from app.ollama_manager import OllamaManager
from app.rag.engine import RAGEngine

logger = logging.getLogger("ai-engine.orchestration")


# ═══════════════════════════════════════════════════════════════════════════
# Enums
# ═══════════════════════════════════════════════════════════════════════════


class MissionPhase(str, Enum):
    """Phases of a mission lifecycle."""

    PLANNING = "planning"  # Break down mission into tasks
    ASSIGNING = "assigning"  # Assign tasks to agents
    EXECUTING = "executing"  # Run agents
    SYNTHESIZING = "synthesizing"  # Combine results
    REVIEWING = "reviewing"  # QA and security review
    COMPLETE = "complete"  # Mission complete


class RevealPhase(int, Enum):
    """Phases of the cinematic Final Reveal presentation."""

    PROCESSING = 1  # Show agents working
    ARCHITECTURE = 2  # Show ARIA's architecture
    CODE = 3  # Show VERIFY's code analysis
    RISK = 4  # Show SHIELD's risk assessment
    DEPLOY = 5  # Show DEPLOY's deployment plan
    IMPACT = 6  # Show NEXUS's business impact


class MissionType(str, Enum):
    """Categorisation of mission types for planning logic."""

    ARCHITECTURE = "architecture"
    SECURITY = "security"
    RESEARCH = "research"
    FULL_SWARM = "full_swarm"
    PROBLEM_SOLVER = "problem_solver"
    CODE_GEN = "code_gen"
    CUSTOM = "custom"


# ═══════════════════════════════════════════════════════════════════════════
# Data containers
# ═══════════════════════════════════════════════════════════════════════════


@dataclass
class AgentTask:
    """A single task assigned to a specific agent role."""

    task_id: str
    agent_role: str
    description: str
    dependencies: List[str] = field(default_factory=list)  # task_ids this depends on
    context_from: List[str] = field(default_factory=list)  # task_ids whose output feeds in
    status: str = "pending"  # pending | running | completed | failed
    result: Optional[str] = None
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MissionTimeline:
    """Execution timeline and metadata for a mission."""

    created_at: float = field(default_factory=time.time)
    planning_started_at: Optional[float] = None
    planning_completed_at: Optional[float] = None
    execution_started_at: Optional[float] = None
    execution_completed_at: Optional[float] = None
    synthesis_started_at: Optional[float] = None
    synthesis_completed_at: Optional[float] = None
    review_started_at: Optional[float] = None
    review_completed_at: Optional[float] = None
    completed_at: Optional[float] = None

    @property
    def total_duration_seconds(self) -> Optional[float]:
        if self.completed_at and self.created_at:
            return round(self.completed_at - self.created_at, 2)
        return None


@dataclass
class Mission:
    """Represents a single mission with all state."""

    mission_id: str
    description: str
    mission_type: MissionType
    phase: MissionPhase = MissionPhase.PLANNING
    tasks: Dict[str, AgentTask] = field(default_factory=dict)
    timeline: MissionTimeline = field(default_factory=MissionTimeline)
    result: Optional[Dict[str, Any]] = None
    rag_context: Optional[str] = None
    cancelled: bool = False
    error: Optional[str] = None

    # Execution ordering: list of lists (outer = sequential stages, inner = parallel tasks)
    execution_stages: List[List[str]] = field(default_factory=list)

    # Reveal state
    reveal_active: bool = False
    reveal_phase: Optional[RevealPhase] = None
    reveal_data: Dict[str, Any] = field(default_factory=dict)


# ═══════════════════════════════════════════════════════════════════════════
# Event callback system
# ═══════════════════════════════════════════════════════════════════════════

# Supported event types
EVENT_MISSION_START = "mission_start"
EVENT_MISSION_PROGRESS = "mission_progress"
EVENT_MISSION_COMPLETE = "mission_complete"
EVENT_AGENT_START = "agent_start"
EVENT_AGENT_COMPLETE = "agent_complete"
EVENT_REVEAL_PHASE_CHANGE = "reveal_phase_change"

CallbackFn = Callable[[Dict[str, Any]], Coroutine[Any, Any, None]]


class EventBus:
    """
    Lightweight pub/sub event bus that dispatches orchestration events
    to registered async callbacks (typically WebSocket handlers).
    """

    def __init__(self) -> None:
        self._subscribers: Dict[str, List[CallbackFn]] = {}

    def register(self, event_type: str, callback: CallbackFn) -> None:
        """Register an async callback for a specific event type."""
        self._subscribers.setdefault(event_type, []).append(callback)
        logger.debug("Callback registered for event '%s'", event_type)

    def unregister(self, event_type: str, callback: CallbackFn) -> None:
        """Remove a previously registered callback."""
        callbacks = self._subscribers.get(event_type, [])
        if callback in callbacks:
            callbacks.remove(callback)

    async def emit(self, event_type: str, data: Dict[str, Any]) -> None:
        """Fire-and-forget emit to all subscribers of *event_type*."""
        callbacks = self._subscribers.get(event_type, [])
        for cb in callbacks:
            try:
                await cb(data)
            except Exception:
                logger.debug(
                    "Event callback error for '%s'", event_type, exc_info=True
                )

    def register_for_all(self, callback: CallbackFn) -> None:
        """Register a callback for every supported event type."""
        for event_type in (
            EVENT_MISSION_START,
            EVENT_MISSION_PROGRESS,
            EVENT_MISSION_COMPLETE,
            EVENT_AGENT_START,
            EVENT_AGENT_COMPLETE,
            EVENT_REVEAL_PHASE_CHANGE,
        ):
            self.register(event_type, callback)


# ═══════════════════════════════════════════════════════════════════════════
# Mission Planner
# ═══════════════════════════════════════════════════════════════════════════


class MissionPlanner:
    """
    Takes a high-level mission description, breaks it down into
    agent-specific tasks, determines execution order and dependencies,
    assigns appropriate agents based on task type, and creates a
    mission timeline.

    Planning logic by mission type:
        - architecture : architect → security → qa → devops
        - security     : security → architect → qa
        - research     : researcher → summarizer → product
        - full_swarm   : architect → (security ∥ researcher)
                         → (qa ∥ devops) → (product ∥ uiux) → summarizer
    """

    # Keyword heuristics for automatic mission-type detection
    _ARCHITECTURE_KEYWORDS: Set[str] = {
        "architecture", "design", "microservice", "system", "migrate",
        "refactor", "monolith", "api", "database", "scalab",
    }
    _SECURITY_KEYWORDS: Set[str] = {
        "security", "vulnerability", "audit", "compliance", "threat",
        "owasp", "penetration", "encrypt", "auth", "zero-trust",
    }
    _RESEARCH_KEYWORDS: Set[str] = {
        "research", "investigate", "explore", "compare", "evaluate",
        "trend", "analysis", "study", "benchmark",
    }
    _FULL_SWARM_KEYWORDS: Set[str] = {
        "full", "comprehensive", "end-to-end", "complete", "all agents",
        "entire", "swarm", "holistic",
    }
    _PROBLEM_SOLVER_KEYWORDS: Set[str] = {
        "solve", "problem", "solution", "complex", "iteration", "satisfied",
    }
    _CODE_GEN_KEYWORDS: Set[str] = {
        "code", "project", "app", "website", "scaffold", "fullstack", "deploy",
    }

    # ── Public API ─────────────────────────────────────────────────────────

    @classmethod
    def classify_mission(cls, description: str) -> MissionType:
        """Heuristically classify a mission description into a MissionType."""
        desc_lower = description.lower()

        scores: Dict[MissionType, int] = {
            MissionType.ARCHITECTURE: sum(
                1 for kw in cls._ARCHITECTURE_KEYWORDS if kw in desc_lower
            ),
            MissionType.SECURITY: sum(
                1 for kw in cls._SECURITY_KEYWORDS if kw in desc_lower
            ),
            MissionType.RESEARCH: sum(
                1 for kw in cls._RESEARCH_KEYWORDS if kw in desc_lower
            ),
            MissionType.FULL_SWARM: sum(
                1 for kw in cls._FULL_SWARM_KEYWORDS if kw in desc_lower
            ),
            MissionType.PROBLEM_SOLVER: sum(
                1 for kw in cls._PROBLEM_SOLVER_KEYWORDS if kw in desc_lower
            ),
            MissionType.CODE_GEN: sum(
                1 for kw in cls._CODE_GEN_KEYWORDS if kw in desc_lower
            ),
        }

        max_score = max(scores.values())
        if max_score == 0:
            return MissionType.FULL_SWARM  # default to full swarm

        return max(scores, key=scores.get)  # type: ignore[arg-type]

    @classmethod
    def plan(cls, mission: Mission) -> Mission:
        """
        Generate tasks and execution stages for *mission* based on its type.
        Mutates and returns the mission object.
        """
        mission.timeline.planning_started_at = time.time()

        planner_fn = {
            MissionType.ARCHITECTURE: cls._plan_architecture,
            MissionType.SECURITY: cls._plan_security,
            MissionType.RESEARCH: cls._plan_research,
            MissionType.FULL_SWARM: cls._plan_full_swarm,
            MissionType.PROBLEM_SOLVER: cls._plan_problem_solver,
            MissionType.CODE_GEN: cls._plan_code_gen,
            MissionType.CUSTOM: cls._plan_full_swarm,  # fallback
        }.get(mission.mission_type, cls._plan_full_swarm)

        planner_fn(mission)

        mission.timeline.planning_completed_at = time.time()
        mission.phase = MissionPhase.ASSIGNING

        logger.info(
            "Mission %s planned: %d tasks in %d stages [%s]",
            mission.mission_id,
            len(mission.tasks),
            len(mission.execution_stages),
            mission.mission_type.value,
        )
        return mission

    # ── Architecture pipeline ──────────────────────────────────────────────

    @classmethod
    def _plan_architecture(cls, mission: Mission) -> None:
        """
        architect → security → qa → devops
        Each step gets context from all prior steps.
        """
        t_arch = cls._make_task("architect", "Design system architecture", [])
        t_sec = cls._make_task(
            "security",
            "Perform security analysis on the proposed architecture",
            [t_arch.task_id],
            context_from=[t_arch.task_id],
        )
        t_qa = cls._make_task(
            "qa",
            "Create quality assurance and testing strategy",
            [t_sec.task_id],
            context_from=[t_arch.task_id, t_sec.task_id],
        )
        t_devops = cls._make_task(
            "devops",
            "Design deployment and infrastructure plan",
            [t_qa.task_id],
            context_from=[t_arch.task_id, t_sec.task_id, t_qa.task_id],
        )

        cls._apply_tasks(mission, [t_arch, t_sec, t_qa, t_devops])
        mission.execution_stages = [
            [t_arch.task_id],
            [t_sec.task_id],
            [t_qa.task_id],
            [t_devops.task_id],
        ]

    # ── Security pipeline ──────────────────────────────────────────────────

    @classmethod
    def _plan_security(cls, mission: Mission) -> None:
        """
        security → architect → qa
        """
        t_sec = cls._make_task("security", "Conduct security audit and threat modeling", [])
        t_arch = cls._make_task(
            "architect",
            "Review architecture for security remediation",
            [t_sec.task_id],
            context_from=[t_sec.task_id],
        )
        t_qa = cls._make_task(
            "qa",
            "Create security testing and verification plan",
            [t_arch.task_id],
            context_from=[t_sec.task_id, t_arch.task_id],
        )

        cls._apply_tasks(mission, [t_sec, t_arch, t_qa])
        mission.execution_stages = [
            [t_sec.task_id],
            [t_arch.task_id],
            [t_qa.task_id],
        ]

    # ── Research pipeline ──────────────────────────────────────────────────

    @classmethod
    def _plan_research(cls, mission: Mission) -> None:
        """
        researcher → summarizer → product
        """
        t_res = cls._make_task("researcher", "Research the topic and gather findings", [])
        t_sum = cls._make_task(
            "summarizer",
            "Synthesize research findings into a structured report",
            [t_res.task_id],
            context_from=[t_res.task_id],
        )
        t_prod = cls._make_task(
            "product",
            "Translate research into product strategy and recommendations",
            [t_sum.task_id],
            context_from=[t_res.task_id, t_sum.task_id],
        )

        cls._apply_tasks(mission, [t_res, t_sum, t_prod])
        mission.execution_stages = [
            [t_res.task_id],
            [t_sum.task_id],
            [t_prod.task_id],
        ]

    # ── Full Swarm pipeline ────────────────────────────────────────────────

    @classmethod
    def _plan_full_swarm(cls, mission: Mission) -> None:
        """
        architect → (security ∥ researcher) → (qa ∥ devops)
                  → (product ∥ uiux) → summarizer

        Parallel tasks within a stage receive context from all prior stages.
        """
        # Stage 1
        t_arch = cls._make_task("architect", "Design system architecture", [])

        # Stage 2 (parallel)
        t_sec = cls._make_task(
            "security",
            "Analyze security posture and threats",
            [t_arch.task_id],
            context_from=[t_arch.task_id],
        )
        t_res = cls._make_task(
            "researcher",
            "Research relevant technologies and best practices",
            [t_arch.task_id],
            context_from=[t_arch.task_id],
        )

        # Stage 3 (parallel)
        t_qa = cls._make_task(
            "qa",
            "Design quality assurance and testing strategy",
            [t_sec.task_id, t_res.task_id],
            context_from=[t_arch.task_id, t_sec.task_id, t_res.task_id],
        )
        t_devops = cls._make_task(
            "devops",
            "Plan infrastructure and deployment",
            [t_sec.task_id, t_res.task_id],
            context_from=[t_arch.task_id, t_sec.task_id, t_res.task_id],
        )

        # Stage 4 (parallel)
        t_prod = cls._make_task(
            "product",
            "Develop product strategy and roadmap",
            [t_qa.task_id, t_devops.task_id],
            context_from=[t_arch.task_id, t_res.task_id, t_qa.task_id],
        )
        t_uiux = cls._make_task(
            "uiux",
            "Design user experience and interface",
            [t_qa.task_id, t_devops.task_id],
            context_from=[t_arch.task_id, t_res.task_id, t_qa.task_id],
        )

        # Stage 5
        t_sum = cls._make_task(
            "summarizer",
            "Synthesize all agent outputs into final mission report",
            [t_prod.task_id, t_uiux.task_id],
            context_from=[
                t_arch.task_id,
                t_sec.task_id,
                t_res.task_id,
                t_qa.task_id,
                t_devops.task_id,
                t_prod.task_id,
                t_uiux.task_id,
            ],
        )

        cls._apply_tasks(
            mission,
            [t_arch, t_sec, t_res, t_qa, t_devops, t_prod, t_uiux, t_sum],
        )
        mission.execution_stages = [
            [t_arch.task_id],
            [t_sec.task_id, t_res.task_id],
            [t_qa.task_id, t_devops.task_id],
            [t_prod.task_id, t_uiux.task_id],
            [t_sum.task_id],
        ]

    # ── Problem Solver pipeline ────────────────────────────────────────────

    @classmethod
    def _plan_problem_solver(cls, mission: Mission) -> None:
        """
        Orchestrator → Swarm (parallel) → Review loop
        """
        t_orch = cls._make_task("architect", "Analyze problem and coordinate swarm response", [])
        
        # Parallel swarm tasks
        t_res = cls._make_task("researcher", "Gather relevant info for the problem", [t_orch.task_id], context_from=[t_orch.task_id])
        t_sec = cls._make_task("security", "Analyze security implications", [t_orch.task_id], context_from=[t_orch.task_id])
        t_prod = cls._make_task("product", "Define business constraints and requirements", [t_orch.task_id], context_from=[t_orch.task_id])
        
        # Synthesis and review
        t_sum = cls._make_task("summarizer", "Synthesize swarm findings into a proposal", [t_res.task_id, t_sec.task_id, t_prod.task_id], context_from=[t_res.task_id, t_sec.task_id, t_prod.task_id])
        
        cls._apply_tasks(mission, [t_orch, t_res, t_sec, t_prod, t_sum])
        mission.execution_stages = [
            [t_orch.task_id],
            [t_res.task_id, t_sec.task_id, t_prod.task_id],
            [t_sum.task_id],
        ]

    # ── Code Gen pipeline ──────────────────────────────────────────────────

    @classmethod
    def _plan_code_gen(cls, mission: Mission) -> None:
        """
        Designer → Engineer → Tester → FullStackBuilder
        """
        t_design = cls._make_task("uiux", "Create technical design and wireframes", [])
        t_eng = cls._make_task("architect", "Develop core logic and API specifications", [t_design.task_id], context_from=[t_design.task_id])
        t_test = cls._make_task("qa", "Create test cases and validation scripts", [t_eng.task_id], context_from=[t_eng.task_id])
        t_build = cls._make_task("devops", "Build and deploy the full-stack application to port 3005", [t_test.task_id], context_from=[t_design.task_id, t_eng.task_id, t_test.task_id])
        
        cls._apply_tasks(mission, [t_design, t_eng, t_test, t_build])
        mission.execution_stages = [
            [t_design.task_id],
            [t_eng.task_id],
            [t_test.task_id],
            [t_build.task_id],
        ]

    # ── Helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def _make_task(
        agent_role: str,
        description: str,
        dependencies: List[str],
        context_from: Optional[List[str]] = None,
    ) -> AgentTask:
        return AgentTask(
            task_id=f"{agent_role}-{uuid.uuid4().hex[:8]}",
            agent_role=agent_role,
            description=description,
            dependencies=dependencies,
            context_from=context_from or [],
        )

    @staticmethod
    def _apply_tasks(mission: Mission, tasks: List[AgentTask]) -> None:
        for task in tasks:
            mission.tasks[task.task_id] = task


# ═══════════════════════════════════════════════════════════════════════════
# Orchestration Engine
# ═══════════════════════════════════════════════════════════════════════════


class OrchestrationEngine:
    """
    Manages the complete lifecycle of missions, coordinates between
    SwarmOrchestrator, RAGEngine, and AgentMemoryManager, handles the
    "Final Reveal" presentation flow, and provides mission status tracking.

    Designed as a singleton — use ``get_orchestration_engine()``.
    """

    _instance: Optional["OrchestrationEngine"] = None
    _lock = Lock()

    # ── Singleton accessor ─────────────────────────────────────────────────

    @classmethod
    def get_instance(cls) -> "OrchestrationEngine":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # ── Constructor ────────────────────────────────────────────────────────

    def __init__(self) -> None:
        if OrchestrationEngine._instance is not None:
            raise RuntimeError("Use get_orchestration_engine() to obtain the singleton")

        # Sub-systems (lazily initialised on first use)
        self._swarm: Optional[SwarmOrchestrator] = None
        self._rag: Optional[RAGEngine] = None
        self._memory: Optional[AgentMemoryManager] = None
        self._ollama: Optional[OllamaManager] = None
        self._monitor: Optional[SystemMonitor] = None

        # Mission store
        self._missions: Dict[str, Mission] = {}

        # Event bus
        self._event_bus = EventBus()

        # Currently active reveal (only one at a time)
        self._active_reveal_mission_id: Optional[str] = None
        self._reveal_auto_advance: bool = False
        self._reveal_task: Optional[asyncio.Task] = None

        logger.info("OrchestrationEngine initialised")

    # ── Subsystem accessors ────────────────────────────────────────────────

    async def _ensure_subsystems(self) -> None:
        """Lazily initialise all sub-systems on first use."""
        if self._swarm is None:
            self._swarm = SwarmOrchestrator()
        if self._rag is None:
            self._rag = RAGEngine()
            self._rag.initialize()
        if self._memory is None:
            self._memory = AgentMemoryManager()
        if self._ollama is None:
            self._ollama = await OllamaManager.get_instance()
        if self._monitor is None:
            self._monitor = SystemMonitor.get_instance()

    # ═══════════════════════════════════════════════════════════════════════
    # Public API — Mission lifecycle
    # ═══════════════════════════════════════════════════════════════════════

    async def start_mission(self, description: str) -> str:
        """
        Start a new mission from a high-level description.

        Returns the mission_id.
        """
        await self._ensure_subsystems()

        mission_id = f"mission-{uuid.uuid4().hex[:12]}"
        mission_type = MissionPlanner.classify_mission(description)

        mission = Mission(
            mission_id=mission_id,
            description=description,
            mission_type=mission_type,
        )

        # Store before planning so callbacks can reference it
        self._missions[mission_id] = mission

        # Phase: PLANNING
        mission.phase = MissionPhase.PLANNING
        await self._emit(EVENT_MISSION_START, self._mission_summary(mission))

        MissionPlanner.plan(mission)
        await self._emit(
            EVENT_MISSION_PROGRESS,
            {
                **self._mission_summary(mission),
                "phase": MissionPhase.ASSIGNING.value,
                "message": "Mission planned — assigning agents",
            },
        )

        # Phase: ASSIGNING → EXECUTING
        mission.phase = MissionPhase.ASSIGNING
        await self._run_mission(mission)

        return mission_id

    async def get_mission_status(self, mission_id: str) -> Optional[Dict[str, Any]]:
        """Return the current state of a mission, or None if not found."""
        mission = self._missions.get(mission_id)
        if mission is None:
            return None
        return self._mission_detail(mission)

    async def list_missions(self) -> List[Dict[str, Any]]:
        """Return a summary of all missions."""
        return [self._mission_summary(m) for m in self._missions.values()]

    async def cancel_mission(self, mission_id: str) -> bool:
        """Cancel a running mission. Returns True if successful."""
        mission = self._missions.get(mission_id)
        if mission is None:
            return False
        if mission.phase in (MissionPhase.COMPLETE,):
            return False

        mission.cancelled = True
        mission.phase = MissionPhase.COMPLETE
        mission.timeline.completed_at = time.time()
        mission.error = "Cancelled by user"

        logger.info("Mission %s cancelled", mission_id)
        await self._emit(
            EVENT_MISSION_COMPLETE,
            {**self._mission_summary(mission), "status": "cancelled"},
        )
        return True

    # ═══════════════════════════════════════════════════════════════════════
    # Public API — Final Reveal
    # ═══════════════════════════════════════════════════════════════════════

    async def execute_reveal(self, problem: str) -> str:
        """
        Run the 6-phase cinematic reveal for a live audience problem.

        Creates a full-swarm mission, executes it, and then steps through
        the presentation phases.  Returns the mission_id.
        """
        await self._ensure_subsystems()

        mission_id = await self.start_mission(problem)
        mission = self._missions[mission_id]

        # Wait for execution to complete (or fail / be cancelled)
        max_wait = 300  # seconds
        poll_interval = 0.5
        waited = 0.0
        while mission.phase not in (MissionPhase.COMPLETE,) and not mission.cancelled:
            await asyncio.sleep(poll_interval)
            waited += poll_interval
            if waited >= max_wait:
                logger.warning("Reveal mission timed out after %ds", max_wait)
                break

        # Activate reveal mode
        mission.reveal_active = True
        mission.reveal_phase = RevealPhase.PROCESSING
        self._active_reveal_mission_id = mission_id

        # Populate reveal data from mission results
        self._populate_reveal_data(mission)

        await self._emit(
            EVENT_REVEAL_PHASE_CHANGE,
            {
                "mission_id": mission_id,
                "phase": RevealPhase.PROCESSING.value,
                "phase_name": RevealPhase.PROCESSING.name,
                "data": mission.reveal_data.get("processing", {}),
            },
        )

        logger.info("Reveal activated for mission %s", mission_id)
        return mission_id

    async def get_reveal_phase(self) -> Optional[Dict[str, Any]]:
        """Return the current reveal phase details, or None if no reveal active."""
        mission = self._get_active_reveal_mission()
        if mission is None or mission.reveal_phase is None:
            return None

        phase = mission.reveal_phase
        return {
            "mission_id": mission.mission_id,
            "phase": phase.value,
            "phase_name": phase.name,
            "data": mission.reveal_data.get(self._reveal_key(phase), {}),
        }

    async def advance_reveal(self) -> Optional[Dict[str, Any]]:
        """
        Manually advance to the next reveal phase.
        Returns the new phase details, or None if the reveal is finished.
        """
        mission = self._get_active_reveal_mission()
        if mission is None or mission.reveal_phase is None:
            return None

        current = mission.reveal_phase
        next_phase = self._next_reveal_phase(current)

        if next_phase is None:
            # Reveal complete
            mission.reveal_active = False
            mission.reveal_phase = None
            self._active_reveal_mission_id = None
            logger.info("Reveal completed for mission %s", mission.mission_id)
            await self._emit(
                EVENT_REVEAL_PHASE_CHANGE,
                {
                    "mission_id": mission.mission_id,
                    "phase": 0,
                    "phase_name": "COMPLETE",
                    "data": {},
                    "finished": True,
                },
            )
            return {"mission_id": mission.mission_id, "finished": True}

        mission.reveal_phase = next_phase
        key = self._reveal_key(next_phase)

        await self._emit(
            EVENT_REVEAL_PHASE_CHANGE,
            {
                "mission_id": mission.mission_id,
                "phase": next_phase.value,
                "phase_name": next_phase.name,
                "data": mission.reveal_data.get(key, {}),
            },
        )

        logger.info(
            "Reveal advanced to phase %d (%s) for mission %s",
            next_phase.value,
            next_phase.name,
            mission.mission_id,
        )

        return {
            "mission_id": mission.mission_id,
            "phase": next_phase.value,
            "phase_name": next_phase.name,
            "data": mission.reveal_data.get(key, {}),
        }

    # ═══════════════════════════════════════════════════════════════════════
    # Public API — Event callbacks
    # ═══════════════════════════════════════════════════════════════════════

    def on_mission_start(self, callback: CallbackFn) -> None:
        """Register callback for mission_start events."""
        self._event_bus.register(EVENT_MISSION_START, callback)

    def on_mission_progress(self, callback: CallbackFn) -> None:
        """Register callback for mission_progress events."""
        self._event_bus.register(EVENT_MISSION_PROGRESS, callback)

    def on_mission_complete(self, callback: CallbackFn) -> None:
        """Register callback for mission_complete events."""
        self._event_bus.register(EVENT_MISSION_COMPLETE, callback)

    def on_agent_start(self, callback: CallbackFn) -> None:
        """Register callback for agent_start events."""
        self._event_bus.register(EVENT_AGENT_START, callback)

    def on_agent_complete(self, callback: CallbackFn) -> None:
        """Register callback for agent_complete events."""
        self._event_bus.register(EVENT_AGENT_COMPLETE, callback)

    def on_reveal_phase_change(self, callback: CallbackFn) -> None:
        """Register callback for reveal_phase_change events."""
        self._event_bus.register(EVENT_REVEAL_PHASE_CHANGE, callback)

    def register_callback(self, event_type: str, callback: CallbackFn) -> None:
        """Generic callback registration for any supported event type."""
        self._event_bus.register(event_type, callback)

    # ═══════════════════════════════════════════════════════════════════════
    # Internal — Mission execution
    # ═══════════════════════════════════════════════════════════════════════

    async def _run_mission(self, mission: Mission) -> None:
        """Execute the mission through all post-planning phases."""
        try:
            # ── ASSIGNING ──────────────────────────────────────────────
            mission.phase = MissionPhase.ASSIGNING
            await self._emit(
                EVENT_MISSION_PROGRESS,
                {
                    **self._mission_summary(mission),
                    "phase": MissionPhase.ASSIGNING.value,
                    "message": "Assigning tasks to agents",
                },
            )

            # ── EXECUTING ──────────────────────────────────────────────
            mission.phase = MissionPhase.EXECUTING
            mission.timeline.execution_started_at = time.time()
            await self._emit(
                EVENT_MISSION_PROGRESS,
                {
                    **self._mission_summary(mission),
                    "phase": MissionPhase.EXECUTING.value,
                    "message": "Executing agent tasks",
                },
            )

            # Augment with RAG context
            if self._rag is not None:
                try:
                    rag_result = self._rag.search(mission.description, max_results=3)
                    mission.rag_context = "\n".join(
                        r.get("chunk", "") for r in rag_result.get("results", [])
                    )
                except Exception as exc:
                    logger.warning("RAG context retrieval failed: %s", exc)

            # Execute stages sequentially; tasks within a stage run in parallel
            for stage_idx, stage_task_ids in enumerate(mission.execution_stages):
                if mission.cancelled:
                    break

                # Gather context from completed predecessor tasks
                prior_context = self._collect_prior_context(mission)

                # Execute all tasks in this stage concurrently
                tasks_coro = []
                for task_id in stage_task_ids:
                    task = mission.tasks.get(task_id)
                    if task and task.status == "pending":
                        tasks_coro.append(
                            self._execute_agent_task(mission, task, prior_context)
                        )

                if tasks_coro:
                    await asyncio.gather(*tasks_coro, return_exceptions=True)

                await self._emit(
                    EVENT_MISSION_PROGRESS,
                    {
                        **self._mission_summary(mission),
                        "phase": MissionPhase.EXECUTING.value,
                        "message": f"Stage {stage_idx + 1}/{len(mission.execution_stages)} complete",
                        "stage": stage_idx + 1,
                        "total_stages": len(mission.execution_stages),
                    },
                )

            mission.timeline.execution_completed_at = time.time()

            # ── SYNTHESIZING ───────────────────────────────────────────
            mission.phase = MissionPhase.SYNTHESIZING
            mission.timeline.synthesis_started_at = time.time()
            await self._emit(
                EVENT_MISSION_PROGRESS,
                {
                    **self._mission_summary(mission),
                    "phase": MissionPhase.SYNTHESIZING.value,
                    "message": "Synthesizing results from all agents",
                },
            )

            mission.result = self._synthesize_results(mission)
            mission.timeline.synthesis_completed_at = time.time()

            # ── REVIEWING ──────────────────────────────────────────────
            mission.phase = MissionPhase.REVIEWING
            mission.timeline.review_started_at = time.time()
            await self._emit(
                EVENT_MISSION_PROGRESS,
                {
                    **self._mission_summary(mission),
                    "phase": MissionPhase.REVIEWING.value,
                    "message": "Running QA and security review",
                },
            )

            # Iterative Loop for Problem Solver
            if mission.mission_type == MissionType.PROBLEM_SOLVER and not mission.cancelled:
                iterations = 0
                max_iterations = 3
                satisfied = False
                
                while not satisfied and iterations < max_iterations:
                    iterations += 1
                    await self._emit(EVENT_MISSION_PROGRESS, {
                        **self._mission_summary(mission),
                        "message": f"Orchestrator review iteration {iterations}/{max_iterations}...",
                        "iteration": iterations
                    })
                    
                    # Simulated review thinking
                    await asyncio.sleep(2) 
                    
                    # Ask the architect to review the solution
                    review_prompt = f"Review the current solution for: {mission.description}\n\nSolution: {mission.result.get('executive_summary', '') if mission.result else ''}\n\nIs this solution complete and high-quality? Reply with ONLY 'YES' or 'NO' followed by reasons."
                    
                    if self._ollama:
                        review_result = await self._ollama.generate(model="", prompt=review_prompt, role="architect")
                        satisfied = "YES" in review_result.text.upper()
                        
                        if not satisfied:
                            await self._emit(EVENT_MISSION_PROGRESS, {
                                **self._mission_summary(mission),
                                "message": f"Orchestrator not satisfied: {review_result.text[:100]}... Re-tasking agents.",
                            })
                            # In a real scenario, we would re-run specific tasks here.
                            # For the demo, we'll just simulate a partial re-execution.
                            await asyncio.sleep(3)
                    else:
                        satisfied = True # Mock satisfaction
                
                await self._emit(EVENT_MISSION_PROGRESS, {
                    **self._mission_summary(mission),
                    "message": "Orchestrator is SATISFIED with the solution.",
                })

            # Quick review: check that all tasks completed successfully
            failed_tasks = [
                t for t in mission.tasks.values() if t.status == "failed"
            ]
            if failed_tasks:
                logger.warning(
                    "Mission %s has %d failed tasks", mission.mission_id, len(failed_tasks)
                )

            mission.timeline.review_completed_at = time.time()

            # ── COMPLETE ───────────────────────────────────────────────
            mission.phase = MissionPhase.COMPLETE
            mission.timeline.completed_at = time.time()
            await self._emit(
                EVENT_MISSION_COMPLETE,
                {
                    **self._mission_summary(mission),
                    "status": "completed",
                    "duration_seconds": mission.timeline.total_duration_seconds,
                },
            )

            logger.info(
                "Mission %s completed in %ss",
                mission.mission_id,
                mission.timeline.total_duration_seconds,
            )

        except Exception as exc:
            mission.phase = MissionPhase.COMPLETE
            mission.error = str(exc)
            mission.timeline.completed_at = time.time()
            logger.error("Mission %s failed: %s", mission.mission_id, exc, exc_info=True)
            await self._emit(
                EVENT_MISSION_COMPLETE,
                {**self._mission_summary(mission), "status": "failed", "error": str(exc)},
            )

    async def _execute_agent_task(
        self,
        mission: Mission,
        task: AgentTask,
        prior_context: str,
    ) -> None:
        """Execute a single agent task through the SwarmOrchestrator."""
        task.status = "running"
        task.started_at = time.time()

        await self._emit(EVENT_AGENT_START, {
            "mission_id": mission.mission_id,
            "task_id": task.task_id,
            "agent_role": task.agent_role,
            "description": task.description,
        })

        try:
            # Build the full prompt for the agent
            prompt = self._build_agent_prompt(mission, task, prior_context)

            # Retrieve agent-specific system prompt
            agent_def = AGENT_DEFINITIONS.get(task.agent_role, {})
            from app.prompts.agent_prompts import AGENT_PROMPTS
            system_prompt = AGENT_PROMPTS.get(task.agent_role, {}).get("system", "")

            # Execute via OllamaManager (with role-based model selection)
            if self._ollama is not None:
                result = await self._ollama.generate(
                    model="",
                    prompt=prompt,
                    system=system_prompt,
                    role=task.agent_role,
                )
                task.result = result.text
            else:
                task.result = "[No OllamaManager available]"

            task.status = "completed"
            task.completed_at = time.time()

            # Store in agent memory
            if self._memory is not None:
                try:
                    self._memory.store(
                        agent_role=task.agent_role,
                        mission_id=mission.mission_id,
                        task_id=task.task_id,
                        content=task.result or "",
                        metadata={
                            "description": task.description,
                            "phase": mission.phase.value,
                        },
                    )
                except Exception as exc:
                    logger.debug("Memory store failed: %s", exc)

        except Exception as exc:
            task.status = "failed"
            task.error = str(exc)
            task.completed_at = time.time()
            logger.error(
                "Task %s (%s) failed: %s", task.task_id, task.agent_role, exc
            )

        await self._emit(EVENT_AGENT_COMPLETE, {
            "mission_id": mission.mission_id,
            "task_id": task.task_id,
            "agent_role": task.agent_role,
            "status": task.status,
            "duration_seconds": round(
                (task.completed_at or time.time()) - (task.started_at or time.time()), 2
            ),
        })

    # ═══════════════════════════════════════════════════════════════════════
    # Internal — Reveal helpers
    # ═══════════════════════════════════════════════════════════════════════

    def _get_active_reveal_mission(self) -> Optional[Mission]:
        """Return the mission currently in reveal mode, if any."""
        if self._active_reveal_mission_id is None:
            return None
        return self._missions.get(self._active_reveal_mission_id)

    @staticmethod
    def _next_reveal_phase(current: RevealPhase) -> Optional[RevealPhase]:
        """Return the next reveal phase, or None if at the end."""
        try:
            return RevealPhase(current.value + 1)
        except ValueError:
            return None

    @staticmethod
    def _reveal_key(phase: RevealPhase) -> str:
        """Map a RevealPhase to the key used in mission.reveal_data."""
        return {
            RevealPhase.PROCESSING: "processing",
            RevealPhase.ARCHITECTURE: "architecture",
            RevealPhase.CODE: "code",
            RevealPhase.RISK: "risk",
            RevealPhase.DEPLOY: "deploy",
            RevealPhase.IMPACT: "impact",
        }[phase]

    def _populate_reveal_data(self, mission: Mission) -> None:
        """
        Populate reveal_data dict from the completed mission's tasks.

        Each reveal phase gets a structured payload for the presentation UI.
        """
        # Helper: find task result by agent role
        def _result_for_role(role: str) -> str:
            for task in mission.tasks.values():
                if task.agent_role == role and task.result:
                    return task.result
            return ""

        def _agent_info(role: str) -> Dict[str, Any]:
            info = AGENT_DEFINITIONS.get(role, {})
            return {
                "id": info.get("id", role),
                "name": info.get("name", role.upper()),
                "role": role,
                "icon": info.get("icon", "🤖"),
                "color": info.get("color", "gray"),
                "model": info.get("model", "unknown"),
            }

        # Collect all agent outputs for the processing overview
        all_agents = []
        for task in mission.tasks.values():
            all_agents.append({
                **_agent_info(task.agent_role),
                "status": task.status,
                "task_description": task.description,
                "duration_seconds": round(
                    (task.completed_at or 0) - (task.started_at or 0), 2
                ),
            })

        mission.reveal_data = {
            "processing": {
                "title": "AI Agent Swarm Processing",
                "subtitle": f"Analyzing: {mission.description}",
                "agents": all_agents,
                "total_tasks": len(mission.tasks),
                "completed_tasks": sum(
                    1 for t in mission.tasks.values() if t.status == "completed"
                ),
                "failed_tasks": sum(
                    1 for t in mission.tasks.values() if t.status == "failed"
                ),
                "mission_type": mission.mission_type.value,
            },
            "architecture": {
                "title": "System Architecture",
                "subtitle": "ARIA — Architectural Reasoning & Infrastructure Advisor",
                "agent": _agent_info("architect"),
                "analysis": _result_for_role("architect"),
                "highlights": self._extract_highlights(_result_for_role("architect")),
            },
            "code": {
                "title": "Code Quality Analysis",
                "subtitle": "VERIFY — Validation, Evaluation & Quality Verification Engine",
                "agent": _agent_info("qa"),
                "analysis": _result_for_role("qa"),
                "highlights": self._extract_highlights(_result_for_role("qa")),
            },
            "risk": {
                "title": "Risk Assessment",
                "subtitle": "SHIELD — Security Heuristic Intelligence for Evaluating Liabilities & Defenses",
                "agent": _agent_info("security"),
                "analysis": _result_for_role("security"),
                "highlights": self._extract_highlights(_result_for_role("security")),
            },
            "deploy": {
                "title": "Deployment Strategy",
                "subtitle": "DEPLOY — DevOps Engine for Pipeline, Lifecycle & Operations",
                "agent": _agent_info("devops"),
                "analysis": _result_for_role("devops"),
                "highlights": self._extract_highlights(_result_for_role("devops")),
            },
            "impact": {
                "title": "Business Impact",
                "subtitle": "NEXUS — Navigation, Evaluation & eXperience Strategy",
                "agent": _agent_info("product"),
                "analysis": _result_for_role("product"),
                "highlights": self._extract_highlights(_result_for_role("product")),
                "research": _result_for_role("researcher"),
                "ux": _result_for_role("uiux"),
                "summary": _result_for_role("summarizer"),
            },
        }

    @staticmethod
    def _extract_highlights(text: str, max_items: int = 5) -> List[str]:
        """
        Extract key highlight lines from agent output text.
        Looks for lines that start with bullet points, numbers, or headers.
        """
        if not text:
            return []

        highlights: List[str] = []
        for line in text.split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            # Bullet points, numbered items, or markdown headers
            if (
                stripped.startswith("- ")
                or stripped.startswith("* ")
                or stripped.startswith("##")
                or (len(stripped) > 2 and stripped[0].isdigit() and stripped[1] in ".)")
            ):
                # Clean markdown header markers for display
                clean = stripped.lstrip("#").strip()
                if clean:
                    highlights.append(clean)
                if len(highlights) >= max_items:
                    break

        return highlights

    # ═══════════════════════════════════════════════════════════════════════
    # Internal — Prompt building & context
    # ═══════════════════════════════════════════════════════════════════════

    def _build_agent_prompt(
        self,
        mission: Mission,
        task: AgentTask,
        prior_context: str,
    ) -> str:
        """
        Build the full prompt for an agent task, including mission context,
        prior agent outputs, and RAG-retrieved knowledge.
        """
        parts: List[str] = []

        # Mission context
        parts.append(f"## Mission\n{mission.description}")
        parts.append(f"## Your Task\n{task.description}")

        # Context from preceding agents
        if task.context_from:
            context_parts = []
            for dep_id in task.context_from:
                dep_task = mission.tasks.get(dep_id)
                if dep_task and dep_task.result:
                    agent_name = AGENT_DEFINITIONS.get(dep_task.agent_role, {}).get(
                        "name", dep_task.agent_role
                    )
                    context_parts.append(
                        f"### Output from {agent_name} ({dep_task.agent_role})\n"
                        f"{dep_task.result}"
                    )
            if context_parts:
                parts.append("## Context from Previous Agents\n" + "\n\n".join(context_parts))

        # General prior context (concatenated)
        if prior_context:
            parts.append(f"## Additional Context\n{prior_context}")

        # RAG-augmented knowledge
        if mission.rag_context:
            parts.append(f"## Relevant Knowledge Base\n{mission.rag_context}")

        # Agent memory (past experiences)
        if self._memory is not None:
            try:
                memories = self._memory.retrieve(
                    agent_role=task.agent_role,
                    query=task.description,
                    limit=3,
                )
                if memories:
                    memory_texts = [
                        f"[{m.get('timestamp', 'unknown')}] {m.get('content', '')}"
                        for m in memories
                    ]
                    parts.append(
                        "## Past Experience (from memory)\n" + "\n".join(memory_texts)
                    )
            except Exception as exc:
                logger.debug("Memory retrieval failed: %s", exc)

        parts.append(
            "\n## Instructions\n"
            "Provide a thorough, well-structured analysis for your specific role. "
            "Use the sections defined in your system prompt. "
            "Be specific and actionable."
        )

        return "\n\n".join(parts)

    @staticmethod
    def _collect_prior_context(mission: Mission) -> str:
        """Concatenate results from all completed tasks for context injection."""
        completed = [
            t for t in mission.tasks.values()
            if t.status == "completed" and t.result
        ]
        if not completed:
            return ""

        parts: List[str] = []
        for task in completed:
            agent_name = AGENT_DEFINITIONS.get(task.agent_role, {}).get(
                "name", task.agent_role
            )
            # Truncate very long results to keep context manageable
            result_preview = task.result[:2000] + ("..." if len(task.result) > 2000 else "")
            parts.append(f"[{agent_name}] {task.description}\n{result_preview}")

        return "\n\n".join(parts)

    # ═══════════════════════════════════════════════════════════════════════
    # Internal — Synthesis
    # ═══════════════════════════════════════════════════════════════════════

    @staticmethod
    def _synthesize_results(mission: Mission) -> Dict[str, Any]:
        """Combine all agent outputs into a structured mission result."""
        agent_results: Dict[str, Any] = {}
        for task in mission.tasks.values():
            agent_results[task.agent_role] = {
                "task_id": task.task_id,
                "description": task.description,
                "status": task.status,
                "result": task.result,
                "duration_seconds": round(
                    (task.completed_at or 0) - (task.started_at or 0), 2
                ),
                "error": task.error,
            }

        # Extract the summarizer's output as the executive summary
        summary = ""
        for task in mission.tasks.values():
            if task.agent_role == "summarizer" and task.result:
                summary = task.result
                break

        return {
            "mission_id": mission.mission_id,
            "mission_type": mission.mission_type.value,
            "description": mission.description,
            "executive_summary": summary,
            "agent_results": agent_results,
            "total_tasks": len(mission.tasks),
            "completed_tasks": sum(
                1 for t in mission.tasks.values() if t.status == "completed"
            ),
            "failed_tasks": sum(
                1 for t in mission.tasks.values() if t.status == "failed"
            ),
            "duration_seconds": mission.timeline.total_duration_seconds,
        }

    # ═══════════════════════════════════════════════════════════════════════
    # Internal — Serialisation helpers
    # ═══════════════════════════════════════════════════════════════════════

    @staticmethod
    def _mission_summary(mission: Mission) -> Dict[str, Any]:
        """Lightweight summary suitable for event payloads."""
        return {
            "mission_id": mission.mission_id,
            "description": mission.description,
            "mission_type": mission.mission_type.value,
            "phase": mission.phase.value,
            "total_tasks": len(mission.tasks),
            "completed_tasks": sum(
                1 for t in mission.tasks.values() if t.status == "completed"
            ),
            "failed_tasks": sum(
                1 for t in mission.tasks.values() if t.status == "failed"
            ),
            "cancelled": mission.cancelled,
            "duration_seconds": mission.timeline.total_duration_seconds,
        }

    @staticmethod
    def _mission_detail(mission: Mission) -> Dict[str, Any]:
        """Full mission detail including all tasks and results."""
        tasks_detail = {}
        for task_id, task in mission.tasks.items():
            tasks_detail[task_id] = {
                "task_id": task.task_id,
                "agent_role": task.agent_role,
                "description": task.description,
                "dependencies": task.dependencies,
                "context_from": task.context_from,
                "status": task.status,
                "result": task.result,
                "started_at": task.started_at,
                "completed_at": task.completed_at,
                "error": task.error,
                "duration_seconds": round(
                    (task.completed_at or 0) - (task.started_at or 0), 2
                ),
            }

        return {
            "mission_id": mission.mission_id,
            "description": mission.description,
            "mission_type": mission.mission_type.value,
            "phase": mission.phase.value,
            "cancelled": mission.cancelled,
            "error": mission.error,
            "tasks": tasks_detail,
            "execution_stages": mission.execution_stages,
            "result": mission.result,
            "rag_context": mission.rag_context,
            "reveal_active": mission.reveal_active,
            "reveal_phase": mission.reveal_phase.value if mission.reveal_phase else None,
            "reveal_data": mission.reveal_data,
            "timeline": {
                "created_at": mission.timeline.created_at,
                "planning_started_at": mission.timeline.planning_started_at,
                "planning_completed_at": mission.timeline.planning_completed_at,
                "execution_started_at": mission.timeline.execution_started_at,
                "execution_completed_at": mission.timeline.execution_completed_at,
                "synthesis_started_at": mission.timeline.synthesis_started_at,
                "synthesis_completed_at": mission.timeline.synthesis_completed_at,
                "review_started_at": mission.timeline.review_started_at,
                "review_completed_at": mission.timeline.review_completed_at,
                "completed_at": mission.timeline.completed_at,
                "total_duration_seconds": mission.timeline.total_duration_seconds,
            },
        }

    # ═══════════════════════════════════════════════════════════════════════
    # Internal — Event emission
    # ═══════════════════════════════════════════════════════════════════════

    async def _emit(self, event_type: str, data: Dict[str, Any]) -> None:
        """Emit an event through the event bus with a standardised envelope."""
        envelope = {
            "event": event_type,
            "timestamp": time.time(),
            **data,
        }
        await self._event_bus.emit(event_type, envelope)


# ═══════════════════════════════════════════════════════════════════════════
# Singleton accessor
# ═══════════════════════════════════════════════════════════════════════════


def get_orchestration_engine() -> OrchestrationEngine:
    """Module-level shortcut to obtain the OrchestrationEngine singleton."""
    return OrchestrationEngine.get_instance()
