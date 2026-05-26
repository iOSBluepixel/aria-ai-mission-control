"""
AI Mission Control Engine - Agent Memory Manager
Manages per-agent conversation history, context window budgeting, and
shared cross-agent context with automatic summarization and disk persistence.

Responsibilities:
  - Maintain bounded conversation history per agent (short-term memory)
  - Auto-summarize long conversations when context window approaches limits
  - Manage context window budgets per model (70% system+history / 30% generation)
  - Provide shared key-value context accessible by all agents
  - Persist memory to disk as JSON and reload on startup
  - Expose memory usage statistics per agent
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("ai-engine.memory_manager")

# ---------------------------------------------------------------------------
# Context window sizes per model (in tokens)
# ---------------------------------------------------------------------------

MODEL_CONTEXT_WINDOWS: Dict[str, int] = {
    "qwen2.5:7b": 32_768,         # 32K
    "phi3:mini": 4_096,            # 4K
    "gemma2:2b": 8_192,            # 8K
    "deepseek-coder:6.7b": 16_384, # 16K
    "moondream:latest": 4_096,     # 4K
    "llama3.2:3b": 8_192,          # 8K
}

# Default context window when model is unknown
DEFAULT_CONTEXT_WINDOW: int = 8_192

# Budget split: 70% for system prompt + history, 30% reserved for generation
CONTEXT_HISTORY_RATIO: float = 0.70
CONTEXT_GENERATION_RATIO: float = 0.30

# Default maximum conversation turns to keep before summarization kicks in
DEFAULT_MAX_TURNS: int = 50

# Summarization threshold: when token usage reaches this fraction of the
# history budget, oldest turns are summarized
SUMMARIZATION_THRESHOLD: float = 0.85

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class ConversationTurn:
    """A single conversation turn within an agent's short-term memory."""

    role: str  # "user" or "assistant"
    content: str
    timestamp: float
    tokens: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationTurn":
        return cls(**data)


@dataclass
class AgentMemory:
    """Full memory state for a single agent."""

    agent_id: str
    role: str
    conversations: List[ConversationTurn]  # Short-term (current session)
    summary: str  # Auto-summarized long-term memory
    context: Dict[str, Any]  # Agent-specific context overrides
    total_tokens: int
    max_context_tokens: int  # Depends on the model the agent uses

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "conversations": [t.to_dict() for t in self.conversations],
            "summary": self.summary,
            "context": self.context,
            "total_tokens": self.total_tokens,
            "max_context_tokens": self.max_context_tokens,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentMemory":
        conversations = [
            ConversationTurn.from_dict(t) for t in data.get("conversations", [])
        ]
        return cls(
            agent_id=data["agent_id"],
            role=data["role"],
            conversations=conversations,
            summary=data.get("summary", ""),
            context=data.get("context", {}),
            total_tokens=data.get("total_tokens", 0),
            max_context_tokens=data.get("max_context_tokens", DEFAULT_CONTEXT_WINDOW),
        )


# ---------------------------------------------------------------------------
# Helper: estimate token count from text
# ---------------------------------------------------------------------------

def _estimate_tokens(text: str) -> int:
    """
    Rough token estimate: ~1.3 tokens per word for English text.
    This is a fast approximation; actual tokenization depends on the model's
    BPE vocabulary, but this is sufficient for budgeting purposes.
    """
    if not text:
        return 0
    return max(1, int(len(text.split()) * 1.3))


# ---------------------------------------------------------------------------
# AgentMemoryManager – singleton
# ---------------------------------------------------------------------------


class AgentMemoryManager:
    """
    Central manager for agent memory, context windows, and shared context.

    Design notes
    ------------
    * All disk I/O is async (via ``asyncio.to_thread``) so the event loop
      is never blocked.
    * Conversation history is bounded per agent; when the token budget
      approaches the context window limit, the oldest turns are
      automatically summarized and removed from short-term memory.
      * Shared context is a simple key-value store that any agent can read
      or write, enabling cross-agent information sharing.
    * Memory is persisted to ``./storage/agent_memory/`` as JSON files.
    * The class is a singleton: use ``get_instance()`` to obtain it.
    """

    _instance: Optional["AgentMemoryManager"] = None
    _lock: asyncio.Lock = asyncio.Lock()

    # ---- singleton accessor ------------------------------------------------

    @classmethod
    async def get_instance(cls) -> "AgentMemoryManager":
        """Return (and lazily create) the global singleton."""
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    instance = cls()
                    await instance._initialize()
                    cls._instance = instance
        return cls._instance

    @classmethod
    def get_instance_sync(cls) -> Optional["AgentMemoryManager"]:
        """Synchronous accessor – returns ``None`` if not yet initialised."""
        return cls._instance

    @classmethod
    async def reset_instance(cls) -> None:
        """Reset the singleton (useful for testing)."""
        async with cls._lock:
            if cls._instance is not None:
                await cls._instance._shutdown()
                cls._instance = None

    # ---- construction (private – use get_instance) -------------------------

    def __init__(self) -> None:
        # Per-agent memory
        self._agent_memories: Dict[str, AgentMemory] = {}

        # Shared context (cross-agent key-value store)
        self._shared_context: Dict[str, Any] = {}

        # Role-to-model mapping for context window sizing
        self._role_model_map: Dict[str, str] = {
            "architect": "qwen2.5:7b",
            "security": "phi3:mini",
            "qa": "deepseek-coder:6.7b",
            "devops": "qwen2.5:7b",
            "researcher": "gemma2:2b",
            "product": "qwen2.5:7b",
            "uiux": "moondream:latest",
            "summarizer": "gemma2:2b",
        }

        # Disk persistence
        self._storage_dir: Path = Path(
            os.getenv("AGENT_MEMORY_DIR", "./storage/agent_memory")
        )

        # Auto-save background task
        self._auto_save_interval: int = 60  # seconds
        self._auto_save_task: Optional[asyncio.Task] = None
        self._is_running: bool = False

        # Async lock for concurrent access to shared state
        self._state_lock: asyncio.Lock = asyncio.Lock()

    # ---- lifecycle ---------------------------------------------------------

    async def _initialize(self) -> None:
        """Set up storage directory, load from disk, start auto-save."""
        if self._is_running:
            return

        # Ensure storage directory exists
        await asyncio.to_thread(self._ensure_storage_dir)

        # Load persisted memory
        await self.load_from_disk()

        # Start auto-save loop
        self._auto_save_task = asyncio.create_task(self._auto_save_loop())
        self._is_running = True

        logger.info(
            "AgentMemoryManager initialized – %d agents loaded, storage_dir=%s",
            len(self._agent_memories),
            self._storage_dir,
        )

    async def _shutdown(self) -> None:
        """Gracefully shut down: persist memory, cancel background tasks."""
        self._is_running = False
        if self._auto_save_task and not self._auto_save_task.done():
            self._auto_save_task.cancel()
        # Final save
        await self.save_to_disk()
        logger.info("AgentMemoryManager shut down – memory persisted")

    def _ensure_storage_dir(self) -> None:
        """Create storage directory if it doesn't exist (sync)."""
        self._storage_dir.mkdir(parents=True, exist_ok=True)

    async def _auto_save_loop(self) -> None:
        """Background task: periodically persist memory to disk."""
        while self._is_running:
            try:
                await asyncio.sleep(self._auto_save_interval)
                await self.save_to_disk()
                logger.debug("Auto-saved agent memory to disk")
            except asyncio.CancelledError:
                return
            except Exception:
                logger.warning("Auto-save failed", exc_info=True)

    # ---- internal helpers --------------------------------------------------

    def _get_max_context_tokens(self, role: str) -> int:
        """Determine the max context tokens for an agent based on its role."""
        model = self._role_model_map.get(role, "")
        return MODEL_CONTEXT_WINDOWS.get(model, DEFAULT_CONTEXT_WINDOW)

    def _get_history_budget(self, max_context_tokens: int) -> int:
        """Number of tokens available for system prompt + history (70%)."""
        return int(max_context_tokens * CONTEXT_HISTORY_RATIO)

    def _get_generation_budget(self, max_context_tokens: int) -> int:
        """Number of tokens reserved for new generation (30%)."""
        return int(max_context_tokens * CONTEXT_GENERATION_RATIO)

    def _compute_conversation_tokens(self, conversations: List[ConversationTurn]) -> int:
        """Total tokens across all conversation turns."""
        return sum(t.tokens for t in conversations)

    def _compute_summary_tokens(self, summary: str) -> int:
        """Token estimate for the summary text."""
        return _estimate_tokens(summary)

    def _compute_shared_context_tokens(self) -> int:
        """Rough token estimate for the shared context when serialized."""
        try:
            serialized = json.dumps(self._shared_context)
            return _estimate_tokens(serialized)
        except (TypeError, ValueError):
            return 0

    def _get_or_create_agent_memory(
        self, agent_id: str, role: str = "unknown"
    ) -> AgentMemory:
        """Retrieve existing agent memory or create a new one."""
        if agent_id not in self._agent_memories:
            max_ctx = self._get_max_context_tokens(role)
            self._agent_memories[agent_id] = AgentMemory(
                agent_id=agent_id,
                role=role,
                conversations=[],
                summary="",
                context={},
                total_tokens=0,
                max_context_tokens=max_ctx,
            )
            logger.debug(
                "Created new AgentMemory for %s (role=%s, max_ctx=%d)",
                agent_id,
                role,
                max_ctx,
            )
        return self._agent_memories[agent_id]

    async def _auto_summarize_if_needed(self, agent_id: str) -> None:
        """
        Check if an agent's conversation history is approaching the context
        window limit.  If so, summarize the oldest turns and move them into
        the long-term summary.

        The summarization strategy:
          1. Compute current token usage (summary + conversations + shared ctx).
          2. If usage exceeds SUMMARIZATION_THRESHOLD of the history budget,
             summarize the oldest half of conversations.
          3. The summary is appended (not replaced), so nothing is lost.
          4. Summarized turns are removed from short-term memory.
        """
        memory = self._agent_memories.get(agent_id)
        if memory is None:
            return

        history_budget = self._get_history_budget(memory.max_context_tokens)
        threshold_tokens = int(history_budget * SUMMARIZATION_THRESHOLD)

        # Current usage: summary tokens + conversation tokens + shared context
        summary_tokens = self._compute_summary_tokens(memory.summary)
        conv_tokens = self._compute_conversation_tokens(memory.conversations)
        shared_tokens = self._compute_shared_context_tokens()
        current_usage = summary_tokens + conv_tokens + shared_tokens

        if current_usage < threshold_tokens:
            return

        # Need to summarize – take the oldest half of the conversations
        if not memory.conversations:
            return

        split_idx = len(memory.conversations) // 2
        if split_idx == 0:
            split_idx = 1  # At least summarize one turn

        turns_to_summarize = memory.conversations[:split_idx]
        remaining_turns = memory.conversations[split_idx:]

        # Build a text block from the old turns for summarization
        summarized_text = self._build_summary_text(turns_to_summarize)

        # Append to existing summary
        if memory.summary:
            memory.summary = (
                f"{memory.summary}\n\n[Earlier conversation - "
                f"summarized at {time.strftime('%Y-%m-%d %H:%M:%S')}]:\n"
                f"{summarized_text}"
            )
        else:
            memory.summary = (
                f"[Conversation summary - "
                f"generated at {time.strftime('%Y-%m-%d %H:%M:%S')}]:\n"
                f"{summarized_text}"
            )

        # Update conversations and recalculate tokens
        memory.conversations = remaining_turns
        memory.total_tokens = (
            self._compute_summary_tokens(memory.summary)
            + self._compute_conversation_tokens(memory.conversations)
            + shared_tokens
        )

        logger.info(
            "Auto-summarized %d turns for agent %s – new token count: %d / %d",
            len(turns_to_summarize),
            agent_id,
            memory.total_tokens,
            history_budget,
        )

    def _build_summary_text(self, turns: List[ConversationTurn]) -> str:
        """
        Convert a list of conversation turns into a condensed summary string.
        In production, this would call the LLM to generate a proper summary.
        Here we use a deterministic compression that preserves key information.
        """
        lines: List[str] = []
        for turn in turns:
            # Truncate very long content to keep summary manageable
            content_preview = turn.content
            if len(content_preview) > 300:
                content_preview = content_preview[:297] + "..."
            lines.append(f"{turn.role.capitalize()}: {content_preview}")
        return "\n".join(lines)

    # ---- public API: conversation management -------------------------------

    async def add_turn(
        self,
        agent_id: str,
        role: str,
        content: str,
        tokens: Optional[int] = None,
    ) -> None:
        """
        Add a conversation turn to an agent's short-term memory.

        Args:
            agent_id: Unique identifier for the agent.
            role: "user" or "assistant".
            content: The text content of the turn.
            tokens: Token count for this turn. If None, it's estimated.
        """
        async with self._state_lock:
            memory = self._get_or_create_agent_memory(agent_id)

            # Update role if it changed (e.g., first interaction)
            if memory.role == "unknown" and role in ("user", "assistant"):
                pass  # Keep the agent-level role, not the turn role

            if tokens is None:
                tokens = _estimate_tokens(content)

            turn = ConversationTurn(
                role=role,
                content=content,
                timestamp=time.time(),
                tokens=tokens,
            )

            memory.conversations.append(turn)
            memory.total_tokens += tokens

            # Check if auto-summarization is needed
            await self._auto_summarize_if_needed(agent_id)

            logger.debug(
                "Added %s turn to %s (%d tokens, total: %d)",
                role,
                agent_id,
                tokens,
                memory.total_tokens,
            )

    async def get_context(self, agent_id: str) -> Dict[str, Any]:
        """
        Get the full context for an agent suitable for inference.

        Returns a dictionary with:
          - "summary": Long-term summary of old conversations
          - "recent_turns": Recent conversation turns (short-term)
          - "shared_context": Cross-agent shared context
          - "tokens_used": Total tokens currently in use
          - "tokens_budget": Maximum tokens for system + history
          - "generation_budget": Tokens reserved for new generation
        """
        async with self._state_lock:
            memory = self._agent_memories.get(agent_id)
            if memory is None:
                return {
                    "summary": "",
                    "recent_turns": [],
                    "shared_context": self._shared_context.copy(),
                    "tokens_used": 0,
                    "tokens_budget": self._get_history_budget(DEFAULT_CONTEXT_WINDOW),
                    "generation_budget": self._get_generation_budget(DEFAULT_CONTEXT_WINDOW),
                }

            return {
                "summary": memory.summary,
                "recent_turns": [t.to_dict() for t in memory.conversations],
                "shared_context": self._shared_context.copy(),
                "tokens_used": memory.total_tokens,
                "tokens_budget": self._get_history_budget(memory.max_context_tokens),
                "generation_budget": self._get_generation_budget(memory.max_context_tokens),
            }

    async def get_history(
        self, agent_id: str, last_n: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get the most recent N conversation turns for an agent.

        Args:
            agent_id: The agent identifier.
            last_n: Number of recent turns to return.

        Returns:
            List of turn dictionaries (most recent last).
        """
        async with self._state_lock:
            memory = self._agent_memories.get(agent_id)
            if memory is None:
                return []

            turns = memory.conversations[-last_n:]
            return [t.to_dict() for t in turns]

    # ---- public API: shared context ----------------------------------------

    async def update_shared_context(self, key: str, value: Any) -> None:
        """
        Update a key in the shared cross-agent context.

        Args:
            key: Context key (e.g., "architecture_decisions",
                 "security_findings", "test_results").
            value: Any JSON-serializable value.
        """
        async with self._state_lock:
            self._shared_context[key] = value
            logger.debug("Shared context updated: %s", key)

    async def get_shared_context(self) -> Dict[str, Any]:
        """
        Get the entire shared context dictionary.

        Returns:
            A copy of the shared context key-value store.
        """
        async with self._state_lock:
            return self._shared_context.copy()

    # ---- public API: summarization -----------------------------------------

    async def summarize_agent_memory(self, agent_id: str) -> Optional[str]:
        """
        Force summarization of an agent's entire conversation history.

        All conversation turns are compressed into the long-term summary
        and the short-term conversation list is cleared.

        Args:
            agent_id: The agent to summarize.

        Returns:
            The new summary string, or None if the agent doesn't exist.
        """
        async with self._state_lock:
            memory = self._agent_memories.get(agent_id)
            if memory is None:
                logger.warning("Cannot summarize unknown agent: %s", agent_id)
                return None

            if not memory.conversations:
                return memory.summary

            # Build summary from all turns
            all_turns_text = self._build_summary_text(memory.conversations)

            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            if memory.summary:
                memory.summary = (
                    f"{memory.summary}\n\n"
                    f"[Full history summarized at {timestamp}]:\n"
                    f"{all_turns_text}"
                )
            else:
                memory.summary = (
                    f"[Full history summarized at {timestamp}]:\n"
                    f"{all_turns_text}"
                )

            # Clear short-term memory
            memory.conversations = []

            # Recalculate tokens
            shared_tokens = self._compute_shared_context_tokens()
            memory.total_tokens = (
                self._compute_summary_tokens(memory.summary) + shared_tokens
            )

            logger.info(
                "Force-summarized all turns for agent %s – new token count: %d",
                agent_id,
                memory.total_tokens,
            )

            return memory.summary

    # ---- public API: memory management -------------------------------------

    async def clear_agent_memory(self, agent_id: str) -> bool:
        """
        Clear all memory (short-term + long-term) for a specific agent.

        Args:
            agent_id: The agent whose memory to clear.

        Returns:
            True if the agent's memory was found and cleared, False otherwise.
        """
        async with self._state_lock:
            if agent_id not in self._agent_memories:
                logger.warning("Cannot clear unknown agent: %s", agent_id)
                return False

            memory = self._agent_memories[agent_id]
            memory.conversations = []
            memory.summary = ""
            memory.context = {}
            memory.total_tokens = 0

            logger.info("Cleared memory for agent %s", agent_id)
            return True

    async def clear_all_memory(self) -> None:
        """Clear all agent memories and shared context."""
        async with self._state_lock:
            self._agent_memories.clear()
            self._shared_context.clear()
            logger.info("Cleared all agent memories and shared context")

    # ---- public API: disk persistence --------------------------------------

    async def save_to_disk(self) -> None:
        """
        Persist all agent memories and shared context to disk as JSON files.

        File layout:
          <storage_dir>/shared_context.json   – shared key-value store
          <storage_dir>/<agent_id>.json       – per-agent memory
        """
        async with self._state_lock:
            try:
                # Ensure directory exists
                await asyncio.to_thread(self._ensure_storage_dir)

                # Save shared context
                shared_path = self._storage_dir / "shared_context.json"
                shared_data = json.dumps(self._shared_context, indent=2, default=str)
                await asyncio.to_thread(self._write_json_file, shared_path, shared_data)

                # Save each agent's memory
                for agent_id, memory in self._agent_memories.items():
                    # Sanitize agent_id for filename (replace path separators)
                    safe_id = agent_id.replace("/", "_").replace("\\", "_")
                    agent_path = self._storage_dir / f"{safe_id}.json"
                    agent_data = json.dumps(memory.to_dict(), indent=2, default=str)
                    await asyncio.to_thread(self._write_json_file, agent_path, agent_data)

                logger.debug(
                    "Saved %d agent memories and shared context to %s",
                    len(self._agent_memories),
                    self._storage_dir,
                )

            except Exception:
                logger.error("Failed to save memory to disk", exc_info=True)

    async def load_from_disk(self) -> None:
        """
        Load all agent memories and shared context from disk.

        Silently skips if the storage directory or files don't exist.
        """
        async with self._state_lock:
            try:
                if not self._storage_dir.exists():
                    logger.debug("Storage directory does not exist: %s", self._storage_dir)
                    return

                # Load shared context
                shared_path = self._storage_dir / "shared_context.json"
                if shared_path.exists():
                    data = await asyncio.to_thread(self._read_json_file, shared_path)
                    if data is not None:
                        self._shared_context = data
                        logger.debug("Loaded shared context from disk")

                # Load each agent's memory
                for json_file in self._storage_dir.glob("*.json"):
                    if json_file.name == "shared_context.json":
                        continue

                    try:
                        data = await asyncio.to_thread(self._read_json_file, json_file)
                        if data is not None and "agent_id" in data:
                            memory = AgentMemory.from_dict(data)
                            self._agent_memories[memory.agent_id] = memory
                            logger.debug(
                                "Loaded memory for agent %s from disk", memory.agent_id
                            )
                    except Exception:
                        logger.warning(
                            "Failed to load agent memory from %s",
                            json_file.name,
                            exc_info=True,
                        )

                logger.info(
                    "Loaded %d agent memories from %s",
                    len(self._agent_memories),
                    self._storage_dir,
                )

            except Exception:
                logger.error("Failed to load memory from disk", exc_info=True)

    @staticmethod
    def _write_json_file(path: Path, data: str) -> None:
        """Write JSON string to a file (sync, called via to_thread)."""
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)

    @staticmethod
    def _read_json_file(path: Path) -> Optional[Dict[str, Any]]:
        """Read and parse a JSON file (sync, called via to_thread)."""
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ---- public API: statistics --------------------------------------------

    async def get_memory_stats(self) -> Dict[str, Any]:
        """
        Get memory usage statistics for all agents.

        Returns a dictionary with per-agent stats and global totals:
          {
            "agents": {
              "<agent_id>": {
                "role": str,
                "conversation_turns": int,
                "conversation_tokens": int,
                "summary_tokens": int,
                "total_tokens": int,
                "max_context_tokens": int,
                "history_budget": int,
                "generation_budget": int,
                "utilization_pct": float,
              },
              ...
            },
            "shared_context_keys": int,
            "shared_context_tokens_est": int,
            "total_agents": int,
            "total_tokens_all_agents": int,
          }
        """
        async with self._state_lock:
            agents: Dict[str, Dict[str, Any]] = {}
            total_tokens_all = 0

            for agent_id, memory in self._agent_memories.items():
                conv_tokens = self._compute_conversation_tokens(memory.conversations)
                summary_tokens = self._compute_summary_tokens(memory.summary)
                history_budget = self._get_history_budget(memory.max_context_tokens)
                generation_budget = self._get_generation_budget(memory.max_context_tokens)
                utilization = (
                    (memory.total_tokens / history_budget * 100)
                    if history_budget > 0
                    else 0.0
                )

                agents[agent_id] = {
                    "role": memory.role,
                    "conversation_turns": len(memory.conversations),
                    "conversation_tokens": conv_tokens,
                    "summary_tokens": summary_tokens,
                    "total_tokens": memory.total_tokens,
                    "max_context_tokens": memory.max_context_tokens,
                    "history_budget": history_budget,
                    "generation_budget": generation_budget,
                    "utilization_pct": round(utilization, 1),
                }
                total_tokens_all += memory.total_tokens

            shared_tokens = self._compute_shared_context_tokens()

            return {
                "agents": agents,
                "shared_context_keys": len(self._shared_context),
                "shared_context_tokens_est": shared_tokens,
                "total_agents": len(self._agent_memories),
                "total_tokens_all_agents": total_tokens_all,
            }

    # ---- public API: agent registration ------------------------------------

    async def register_agent(
        self,
        agent_id: str,
        role: str,
        model: Optional[str] = None,
    ) -> None:
        """
        Explicitly register an agent with a known role and model.
        This sets up the correct context window size before any
        conversation turns are added.

        Args:
            agent_id: Unique agent identifier.
            role: Agent role (e.g., "architect", "security").
            model: Optional model override for context window sizing.
        """
        async with self._state_lock:
            max_ctx = DEFAULT_CONTEXT_WINDOW
            if model and model in MODEL_CONTEXT_WINDOWS:
                max_ctx = MODEL_CONTEXT_WINDOWS[model]
            else:
                max_ctx = self._get_max_context_tokens(role)

            if agent_id in self._agent_memories:
                # Update existing agent's configuration
                self._agent_memories[agent_id].role = role
                self._agent_memories[agent_id].max_context_tokens = max_ctx
            else:
                self._agent_memories[agent_id] = AgentMemory(
                    agent_id=agent_id,
                    role=role,
                    conversations=[],
                    summary="",
                    context={},
                    total_tokens=0,
                    max_context_tokens=max_ctx,
                )

            # Update role-to-model mapping if model is specified
            if model:
                self._role_model_map[role] = model

            logger.info(
                "Registered agent %s (role=%s, max_ctx=%d)",
                agent_id,
                role,
                max_ctx,
            )

    # ---- public API: context window info -----------------------------------

    def get_model_context_window(self, model: str) -> int:
        """Return the context window size (in tokens) for a given model."""
        return MODEL_CONTEXT_WINDOWS.get(model, DEFAULT_CONTEXT_WINDOW)

    def get_all_context_windows(self) -> Dict[str, int]:
        """Return a copy of all model context window sizes."""
        return MODEL_CONTEXT_WINDOWS.copy()
