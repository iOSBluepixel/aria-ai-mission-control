"""
Smart Orchestrator — Problem Solver Engine
==========================================
1. Analyzes the problem with an LLM to decide which agents are needed and why.
2. Runs selected agents in parallel (asyncio.gather).
3. Synthesizes all outputs into a unified response.
4. Streams every step as events via async generator.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

try:
    from duckduckgo_search import DDGS
    HAS_SEARCH = True
except ImportError:
    HAS_SEARCH = False

from app.agents.definitions import AGENTS
from app.ollama_manager import OllamaManager

logger = logging.getLogger("ai-engine.smart_orchestrator")

# ---------------------------------------------------------------------------
# Event helpers
# ---------------------------------------------------------------------------

def _evt(kind: str, **kwargs) -> Dict[str, Any]:
    return {"id": str(uuid.uuid4()), "type": kind, "timestamp": int(time.time() * 1000), **kwargs}


# ---------------------------------------------------------------------------
# Orchestrator — selects agents, runs in parallel, synthesizes
# ---------------------------------------------------------------------------

class SmartOrchestrator:
    """
    Analyzes a problem, selects the most relevant agents, runs them
    in parallel, and synthesises a unified answer.
    """

    PLAN_SYSTEM = (
        "You are an expert orchestrator for a 16-agent AI consulting firm specializing in IoT, AI/ML, and enterprise technology.\n"
        "Given a problem or question, select the most relevant agents from this list:\n"
        + "\n".join(f"- {role}: {defn['goal']}" for role, defn in AGENTS.items()) +
        "\n\nRespond ONLY with valid JSON in this exact format:\n"
        '{"selected_agents": ["role1", "role2"], "reasoning": "one sentence why these agents", "tasks": {"role1": "specific sub-task for role1", "role2": "specific sub-task for role2"}}\n'
        "Select 3-4 agents maximum. Do not select agents that are irrelevant. Be decisive and minimal."
    )

    SYNTHESIS_SYSTEM = (
        "You are a senior consultant synthesizing insights from multiple specialist agents into a unified executive briefing.\n"
        "Write a clear, structured response with:\n"
        "1. Executive Summary (2-3 sentences)\n"
        "2. Key Findings per domain\n"
        "3. Top 5 Actionable Recommendations with priority\n"
        "4. Immediate Next Steps (this week)\n"
        "Be specific, practical, and concise. Use Markdown formatting for the entire response."
    )

    DEEP_THINK_PROMPT = (
        "\n\nCRITICAL: Before answering, use <think> tags to think step-by-step about the problem. "
        "Perform deep reasoning, identify edge cases. IF the user asks about 'latest trends', 'current events', 'recent data', "
        "or specific local markets/industries (like Ahmedabad IoT), YOU MUST SEARCH THE INTERNET. "
        "To search, output exactly: SEARCH: 'your query' inside your <think> tags. "
        "Example: <think>I need to check the latest IOT trends in India. SEARCH: 'IOT hardware startups Ahmedabad 2024'</think>\n"
    )

    def __init__(self) -> None:
        self._ollama: Optional[OllamaManager] = None

    async def _get_ollama(self) -> OllamaManager:
        if self._ollama is None:
            self._ollama = await OllamaManager.get_instance()
        return self._ollama

    # ── Plan ────────────────────────────────────────────────────────────────

    async def _plan(self, problem: str, context: str = "") -> Dict[str, Any]:
        """Ask LLM which agents to select and what tasks to assign them."""
        ollama = await self._get_ollama()
        
        full_prompt = f"Problem to solve:\n{problem}"
        if context:
            full_prompt = f"{context}Current Problem to solve:\n{problem}"
            
        try:
            result = await ollama.generate(
                model="qwen2.5:7b",
                prompt=full_prompt,
                system=self.PLAN_SYSTEM,
            )
            # Parse JSON from response
            text = result.text.strip()
            # Find JSON block
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                plan = json.loads(text[start:end])
                # Validate
                selected = [r for r in plan.get("selected_agents", []) if r in AGENTS]
                if selected:
                    return {
                        "selected_agents": selected,
                        "reasoning": plan.get("reasoning", "Selected based on problem keywords"),
                        "tasks": plan.get("tasks", {}),
                    }
        except Exception as exc:
            logger.warning("Planning LLM call failed: %s — using keyword fallback", exc)

        # Keyword fallback
        return self._keyword_plan(problem)

    def _keyword_plan(self, problem: str) -> Dict[str, Any]:
        """Simple keyword-based agent selection fallback."""
        prob_lower = problem.lower()
        scores: Dict[str, int] = {}
        for role, defn in AGENTS.items():
            score = sum(1 for kw in defn["keywords"] if kw in prob_lower)
            if score > 0:
                scores[role] = score

        # Always include at least 3 agents
        sorted_roles = sorted(scores, key=lambda r: -scores[r])
        selected = sorted_roles[:4] if sorted_roles else list(AGENTS.keys())[:3]
        # Always add ceo_strategy as baseline orchestrator
        for always in ["ceo_strategy"]:
            if always not in selected and len(selected) < 4:
                selected.append(always)

        return {
            "selected_agents": selected[:4],
            "reasoning": "Selected based on problem domain keywords",
            "tasks": {role: f"Analyze the following from your expertise: {problem}" for role in selected},
        }

    # ── Run single agent ────────────────────────────────────────────────────

    async def _run_agent(
        self,
        role: str,
        task: str,
        problem: str,
        context: str = "",
        event_queue: Optional[asyncio.Queue] = None,
    ) -> Dict[str, Any]:
        """Run a single agent and push events to the queue."""
        defn = AGENTS[role]
        name = defn["name"]
        color = defn["color"]

        async def emit(kind: str, **kwargs):
            if event_queue:
                await event_queue.put(_evt(kind, agent=name, role=role, color=color, **kwargs))

        await emit("agent:thinking", message=f"Received task: {task}")
        await asyncio.sleep(0.1)

        try:
            ollama = await self._get_ollama()

            system_prompt = (
                f"You are {name}.\n"
                f"Goal: {defn['goal']}\n"
                f"Your background: {defn['backstory']}\n\n"
                f"Expected output format: {defn['expected_output']}"
                + self.DEEP_THINK_PROMPT
            )

            full_prompt = f"Overall problem: {problem}\n\nYour specific task: {task}"
            if context:
                full_prompt = f"Context from orchestrator: {context}\n\n{full_prompt}"

            # Use gemma2:2b (1.6GB) for individual agents — fast and RAM-efficient.
            # qwen2.5:7b (4.7GB) is reserved ONLY for final synthesis.
            agent_model = "gemma2:2b"
            await emit("agent:working", message=f"Generating analysis with {agent_model}…")

            result = await ollama.generate(
                model=agent_model,
                prompt=full_prompt,
                system=system_prompt,
            )

            output = result.text.strip()
            
            # --- Deep Thinking Extraction ---
            thought_match = re.search(r"<think>(.*?)</think>", output, re.DOTALL)
            if thought_match:
                thought = thought_match.group(1).strip()
                await emit("agent:thought", message=thought)
                
                # Check for SEARCH command
                search_match = re.search(r"SEARCH:\s*['\"]?(.*?)['\"]?(\s*</think>|$)", thought)
                if search_match:
                    search_query = search_match.group(1).strip()
                    search_results = await self._search_internet(search_query)
                    await emit("agent:working", message=f"Searching the web for: {search_query}…")
                    
                    # Second pass with search results
                    context_with_search = f"{context}\n\nInternet Search Results for '{search_query}':\n{search_results}"
                    full_prompt = f"Overall problem: {problem}\n\nYour specific task: {task}"
                    full_prompt = f"Context from orchestrator: {context_with_search}\n\n{full_prompt}"
                    
                    result = await ollama.generate(
                        model="gemma2:2b",
                        prompt=full_prompt,
                        system=system_prompt,
                    )
                    output = result.text.strip()

            # Remove thought tags from final output
            final_output = re.sub(r"<think>.*?</think>", "", output, flags=re.DOTALL).strip()
            
            tokens = result.eval_count or len(final_output.split())
            await emit("agent:result", message=final_output, tokens=tokens, full_output=final_output)

            return {"role": role, "name": name, "output": final_output, "tokens": tokens, "status": "complete"}

        except Exception as exc:
            logger.error("Agent %s failed: %s", role, exc)
            await emit("agent:error", message=f"Failed: {exc}")
            return {"role": role, "name": name, "output": f"[Agent unavailable: {exc}]", "tokens": 0, "status": "error"}

    # ── Synthesize ──────────────────────────────────────────────────────────

    async def _synthesize(
        self,
        problem: str,
        agent_outputs: List[Dict[str, Any]],
        event_queue: Optional[asyncio.Queue] = None,
        context: str = "",
    ) -> str:
        """Combine all agent outputs into a unified executive briefing."""
        if event_queue:
            await event_queue.put(_evt(
                "orchestrator:synthesizing",
                agent="ORCHESTRATOR",
                color="cyan",
                message=f"Combining {len(agent_outputs)} agent reports into unified solution…",
            ))

        combined = "\n\n".join(
            f"=== {out['name']} ===\n{out['output']}"
            for out in agent_outputs if out.get("output")
        )

        full_prompt = f"Original problem:\n{problem}\n\nAgent reports:\n{combined}"
        if context:
            full_prompt = f"{context}\n{full_prompt}"

        try:
            ollama = await self._get_ollama()
            result = await ollama.generate(
                model="qwen2.5:7b",
                prompt=full_prompt,
                system=self.SYNTHESIS_SYSTEM,
            )
            return result.text.strip()
        except Exception as exc:
            logger.warning("Synthesis failed: %s", exc)
            return combined

    # ── Main entry: solve ────────────────────────────────────────────────────

    async def solve(
        self, problem: str, history: Optional[List[Dict[str, str]]] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Full solve pipeline. Yields event dicts as they happen:
          orchestrator:plan → agent:thinking → agent:working → agent:result → orchestrator:synthesis → solve:complete
        """
        event_queue: asyncio.Queue = asyncio.Queue()
        results: List[Dict[str, Any]] = []
        
        hist_text = ""
        if history:
            hist_text = "Previous Conversation Context:\n" + "\n".join(f"{msg.get('role', 'unknown').upper()}: {msg.get('content', '')}" for msg in history) + "\n\n"

        # ── 1. Plan ──────────────────────────────────────────────────────────
        yield _evt(
            "orchestrator:plan",
            agent="ORCHESTRATOR",
            color="cyan",
            message=f"Analyzing problem: '{problem}' — determining which agents are needed",
        )
        await asyncio.sleep(0.05)

        plan = await self._plan(problem, hist_text)
        selected_roles = plan["selected_agents"]
        reasoning = plan["reasoning"]
        task_map = plan.get("tasks", {})

        yield _evt(
            "orchestrator:plan",
            agent="ORCHESTRATOR",
            color="cyan",
            message=f"Selected {len(selected_roles)} agents: {', '.join(AGENTS[r]['name'] for r in selected_roles)}",
            selected_agents=selected_roles,
            reasoning=reasoning,
        )

        for role in selected_roles:
            task = task_map.get(role, f"Analyze from your domain perspective: {problem}")
            yield _evt(
                "orchestrator:assign",
                agent="ORCHESTRATOR",
                color="cyan",
                message=f"→ Assigning {AGENTS[role]['name']}: {task}",
                role=role,
                task=task,
            )

        await asyncio.sleep(0.1)

        # ── 2. Sequential agent execution ─────────────────────────────────
        # CRITICAL: Run agents ONE AT A TIME — not in parallel.
        # On 16GB RAM, parallel execution loads multiple models simultaneously
        # (each 1.6-4.7GB), causing OOM crashes. Sequential execution keeps
        # only ONE model in RAM at a time.
        yield _evt(
            "orchestrator:dispatch",
            agent="ORCHESTRATOR",
            color="cyan",
            message=f"Running {len(selected_roles)} agents sequentially (memory-safe mode)…",
            selected_agents=selected_roles,
        )

        for idx, role in enumerate(selected_roles):
            task_for_role = task_map.get(role, f"Analyze: {problem}")
            yield _evt(
                "orchestrator:dispatch",
                agent="ORCHESTRATOR",
                color="cyan",
                message=f"[{idx+1}/{len(selected_roles)}] Starting {AGENTS[role]['name']}…",
                role=role,
            )
            # Run this agent and collect its result
            r = await self._run_agent(
                role=role,
                task=task_for_role,
                problem=problem,
                context=hist_text,
                event_queue=event_queue,
            )
            if isinstance(r, dict):
                results.append(r)
            # Drain events after each agent
            while not event_queue.empty():
                yield event_queue.get_nowait()
            # Brief pause to let Ollama's keep_alive TTL reset between agents
            await asyncio.sleep(0.5)

        # ── 3. Synthesis ──────────────────────────────────────────────
        # Unload gemma2:2b BEFORE loading qwen2.5:7b for synthesis.
        # Both can't fit comfortably in the ~10GB we have available for models.
        try:
            ollama_pre = await self._get_ollama()
            await ollama_pre.unload_model("gemma2:2b", reason="pre_synthesis_flush")
            await asyncio.sleep(1.0)  # Let OS reclaim the memory
        except Exception:
            pass

        synthesis = await self._synthesize(problem, results, event_queue, context=hist_text)
        while not event_queue.empty():
            yield event_queue.get_nowait()

        yield _evt(
            "orchestrator:synthesis",
            agent="ORCHESTRATOR",
            color="cyan",
            message=synthesis,
            full_synthesis=synthesis,
        )

        # ── 4. Complete ───────────────────────────────────────────────────
        yield _evt(
            "solve:complete",
            agent="ORCHESTRATOR",
            color="emerald",
            message=f"✓ Mission complete — {len(results)} agents contributed, synthesis ready.",
            selected_agents=selected_roles,
            agent_count=len(results),
        )
        # ── 5. RAM Release ────────────────────────────────────────────────
        try:
            ollama = await self._get_ollama()
            # Unload the primary model to free RAM immediately
            await ollama.unload_model("qwen2.5:7b", reason="mission_complete")
        except Exception as exc:
            logger.debug("Failed to auto-unload model: %s", exc)


    # ── Search Helper ───────────────────────────────────────────────────────

    async def _search_internet(self, query: str) -> str:
        """Search the internet using DuckDuckGo."""
        if not HAS_SEARCH:
            logger.warning("duckduckgo-search not installed. Falling back to internal knowledge.")
            return "[Internet Search Unavailable: duckduckgo-search package not installed]"
            
        try:
            # Run in thread to not block event loop
            loop = asyncio.get_event_loop()
            def sync_search():
                with DDGS() as ddgs:
                    results = list(ddgs.text(query, max_results=3))
                    return "\n\n".join([f"Source: {r['href']}\nContent: {r['body']}" for r in results])
            
            return await loop.run_in_executor(None, sync_search)
        except Exception as exc:
            logger.error("Search failed: %s", exc)
            return f"[Search error: {exc}]"


# Singleton
_orchestrator: Optional[SmartOrchestrator] = None


def get_smart_orchestrator() -> SmartOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = SmartOrchestrator()
    return _orchestrator
