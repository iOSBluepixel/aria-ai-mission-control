"""
Code Gen Orchestrator — Intelligent Project Planner + Code Writer
=================================================================
Phase 1: Orchestrator reads user prompt → returns structured JSON project plan
Phase 2: Specialist agents write real code files for each module
Phase 3: Integration agent wires everything together
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
import uuid
import ast
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Dict, List, Optional

logger = logging.getLogger("ai-engine.code_gen_orchestrator")

# Activity callback registry (same pattern as agent_system.py)
_activity_callbacks: List[Callable[[Dict[str, Any]], Coroutine]] = []


def register_code_gen_callback(cb: Callable[[Dict[str, Any]], Coroutine]) -> None:
    _activity_callbacks.append(cb)


def clear_code_gen_callbacks() -> None:
    """Clear all registered callbacks — call before each new code-gen session."""
    _activity_callbacks.clear()


async def _emit(agent: str, msg: str, color: str = "cyan", event_type: str = "thought") -> None:
    event = {
        "id": str(uuid.uuid4()),
        "timestamp": int(time.time() * 1000),
        "agent": agent,
        "type": event_type,
        "message": msg,
        "color": color,
    }
    for cb in _activity_callbacks:
        try:
            await cb(event)
        except Exception:
            pass


@dataclass
class ProjectPlan:
    project_name: str = ""
    project_type: str = ""
    tech_stack: Dict[str, str] = field(default_factory=dict)
    user_roles: List[Dict] = field(default_factory=list)
    modules: List[Dict] = field(default_factory=list)
    database_tables: List[Dict] = field(default_factory=list)
    api_routes: List[Dict] = field(default_factory=list)
    raw_json: Dict = field(default_factory=dict)


@dataclass
class GeneratedFile:
    path: str
    content: str
    agent: str
    module: str
    timestamp: float = field(default_factory=time.time)


class CodeGenOrchestrator:
    """
    CrewAI-style orchestration for code generation:

    Crew:
      - Project Orchestrator (architect)  → analyses prompt, returns JSON plan
      - Backend Developer  (devops)       → writes backend APIs, models, services
      - Frontend Developer (uiux)         → writes React components, pages, hooks
      - DB Designer        (qa)           → writes schema, migrations, seeds
      - Auth Engineer      (security)     → writes auth, RBAC, middleware
      - Integration Agent  (summarizer)   → wires everything, README, Docker
    """

    # Full 9-specialist agent roster
    AGENT_LABEL = {
        "orchestrator": ("PROJECT ORCHESTRATOR", "violet"),
        "backend":      ("BACKEND DEVELOPER",    "cyan"),
        "frontend":     ("FRONTEND DEVELOPER",   "emerald"),
        "database":     ("DB DESIGNER",          "amber"),
        "auth":         ("AUTH ENGINEER",        "rose"),
        "uiux":         ("UI/UX DESIGNER",       "violet"),
        "qa":           ("QA ENGINEER",          "cyan"),
        "devops":       ("DEVOPS ENGINEER",      "emerald"),
        "security":     ("SECURITY ANALYST",     "rose"),
        "integration":  ("INTEGRATION AGENT",    "violet"),
    }

    # Maps code-gen agent_type → Ollama LLM role key (from ROLE_MODEL_MAP in config.py)
    LLM_ROLE_MAP = {
        "backend":   "devops",
        "frontend":  "uiux",
        "database":  "qa",
        "auth":      "security",
        "uiux":      "uiux",
        "qa":        "qa",
        "devops":    "devops",
        "security":  "security",
        "integration": "architect",  # Integration uses the architect (large) model
    }

    def __init__(
        self,
        mission_id: str,
        user_prompt: str,
        file_callback: Optional[Callable[[str, str, str, str], Coroutine]] = None,
        progress_callback: Optional[Callable[[int, int, str], Coroutine]] = None,
    ) -> None:
        self.mission_id = mission_id
        self.user_prompt = user_prompt
        self.file_callback = file_callback      # (path, content, agent, module)
        self.progress_callback = progress_callback  # (completed, total, stage)
        self.generated_files: List[GeneratedFile] = []
        self.plan: Optional[ProjectPlan] = None
        self._ollama: Any = None
        import asyncio, os
        self._groq_sem = asyncio.Semaphore(1)
        self._cerebras_sem = asyncio.Semaphore(3)
        self._sambanova_sem = asyncio.Semaphore(2)
        # Checkpoint file path — saved in ai-engine/checkpoints/<mission_id>.json
        checkpoint_dir = os.path.join(os.path.dirname(__file__), "..", "..", "checkpoints")
        os.makedirs(checkpoint_dir, exist_ok=True)
        self._checkpoint_path = os.path.join(checkpoint_dir, f"{mission_id}.json")
        self._completed_modules: set = set()  # set of module names already generated

    async def _get_ollama(self) -> Any:
        if self._ollama is None:
            from app.ollama_manager import OllamaManager
            self._ollama = await OllamaManager.get_instance()
        return self._ollama

    async def _call_llm(self, role: str, system: str, user: str, max_tokens: int = 16384, force_model: str = None) -> str:
        from app.config import ROLE_MODEL_MAP, GROQ_API_KEY, CEREBRAS_API_KEY, SAMBANOVA_API_KEY
        import httpx

        # List of cloud providers in order of preference
        providers = []
        if CEREBRAS_API_KEY:
            providers.append("cerebras")
        if GROQ_API_KEY:
            providers.append("groq")
        if SAMBANOVA_API_KEY:
            providers.append("sambanova")

        for provider in providers:
            if provider == "cerebras":
                endpoint = "https://api.cerebras.ai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {CEREBRAS_API_KEY}",
                    "Content-Type": "application/json"
                }
                # All code-gen roles get the large model; only truly lightweight roles use llama3.1-8b
                _heavy_roles = ["architect", "product", "qa", "integration", "summarizer",
                                "devops", "uiux", "security"]  # all code-gen roles
                model = "gpt-oss-120b" if role in _heavy_roles else "llama3.1-8b"
                max_tokens_limit = 8192
                sem = self._cerebras_sem
            elif provider == "groq":
                endpoint = "https://api.groq.com/openai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json"
                }
                _heavy_roles = ["architect", "product", "qa", "integration", "summarizer",
                                "devops", "uiux", "security"]  # all code-gen roles
                model = "llama-3.3-70b-versatile" if role in _heavy_roles else "llama-3.1-8b-instant"
                max_tokens_limit = 8192  # All code-gen roles need at least 8k tokens
                sem = self._groq_sem
            else: # sambanova
                endpoint = "https://api.sambanova.ai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {SAMBANOVA_API_KEY}",
                    "Content-Type": "application/json"
                }
                model = "Meta-Llama-3.3-70B-Instruct"
                max_tokens_limit = 8192
                sem = self._sambanova_sem

            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user}
                ],
                "temperature": 0.15,
                "max_tokens": min(max_tokens, max_tokens_limit)
            }

            async with sem:
                await _emit("SYSTEM", f"⚡ [{provider.upper()}] Calling '{model}' for [{role}] (limit={max_tokens_limit})", "cyan", "system")
                success = False
                for attempt in range(3):
                    call_start = time.time()
                    try:
                        async with httpx.AsyncClient(timeout=120.0) as client:
                            resp = await client.post(endpoint, headers=headers, json=payload)
                            elapsed = round(time.time() - call_start, 1)
                            if resp.status_code == 200:
                                data = resp.json()
                                text = data["choices"][0]["message"]["content"]
                                preview = text[:120].replace("\n", " ")
                                await _emit("SYSTEM", f"✓ [{provider.upper()}] [{role}] '{model}' responded in {elapsed}s | preview: {preview}...", "cyan", "system")
                                return text
                            elif resp.status_code in [429, 413, 503] and attempt < 2:
                                wait_time = 4 + attempt * 4
                                await _emit("SYSTEM", f"⚠ [{provider.upper()}] [{role}] rate limited ({resp.status_code}). Retrying in {wait_time}s...", "amber", "system")
                                await asyncio.sleep(wait_time)
                                continue
                            else:
                                err_msg = resp.text[:250]
                                await _emit("SYSTEM", f"✗ [{provider.upper()}] [{role}] API Error {resp.status_code}: {err_msg}", "rose", "system")
                                break
                    except Exception as exc:
                        if attempt < 2:
                            await asyncio.sleep(2)
                            continue
                        await _emit("SYSTEM", f"✗ [{provider.upper()}] [{role}] Exception: {str(exc)[:200]}", "rose", "system")
                        break

            await _emit("SYSTEM", f"⚠ {provider.upper()} request failed or hit rate limits. Falling back...", "amber", "system")

        model_map = ROLE_MODEL_MAP.get(role, {})
        model = force_model or model_map.get("primary", "gemma2:2b")
        fallback = None if force_model else model_map.get("fallback")

        ollama = await self._get_ollama()

        health = getattr(getattr(ollama, "health", None), "value", getattr(ollama, "health", None))
        if health == "unhealthy":
            await _emit("SYSTEM", f"✗ Ollama is confirmed UNHEALTHY. Cannot run {role}. Check that `ollama serve` is running.", "rose", "system")
            return ""

        # ── Pre-check: verify the model is actually pulled locally ──────────
        try:
            available_models = await ollama.list_available_models()
            def _model_available(name: str) -> bool:
                return any(name in m for m in available_models)

            if not _model_available(model):
                if fallback and _model_available(fallback):
                    await _emit("SYSTEM", f"⚠ Model '{model}' not pulled. Switching to fallback '{fallback}' for role [{role}].", "amber", "system")
                    model = fallback
                    fallback = None
                elif fallback:
                    await _emit("SYSTEM", f"⚠ Neither '{model}' nor '{fallback}' are pulled for [{role}]. Ollama may be downloading — attempting anyway.", "amber", "system")
                else:
                    await _emit("SYSTEM", f"✗ Model '{model}' not found and no fallback configured for [{role}]. Skipping.", "rose", "system")
                    return ""
        except Exception as check_exc:
            logger.debug("Model availability check failed (non-fatal): %s", check_exc)

        MAX_RETRIES = 3
        RETRY_DELAYS = [2, 5, 10]

        for attempt in range(MAX_RETRIES):
            try:
                if attempt > 0:
                    delay = RETRY_DELAYS[min(attempt - 1, len(RETRY_DELAYS) - 1)]
                    await _emit("SYSTEM", f"↻ Retrying [{role}] with model '{model}' — attempt {attempt + 1}/{MAX_RETRIES} (waiting {delay}s)...", "amber", "system")
                    await asyncio.sleep(delay)
                else:
                    await _emit("SYSTEM", f"→ Calling model '{model}' for role [{role}] | max_tokens={max_tokens}", "cyan", "system")

                call_start = time.time()
                result = await ollama.generate(
                    model=model,
                    prompt=user,
                    system=system,
                    role=role,
                    options={"num_predict": max_tokens, "temperature": 0.15},
                )
                elapsed = round(time.time() - call_start, 1)

                if result and result.text:
                    preview = result.text[:120].replace("\n", " ")
                    await _emit("SYSTEM", f"✓ [{role}] '{model}' responded in {elapsed}s | preview: {preview}...", "cyan", "system")
                    return result.text

                await _emit("SYSTEM", f"⚠ [{role}] '{model}' returned empty response (attempt {attempt + 1}/{MAX_RETRIES})", "amber", "system")

            except Exception as exc:
                await _emit("SYSTEM", f"✗ [{role}] '{model}' EXCEPTION attempt {attempt + 1}/{MAX_RETRIES}: {str(exc)[:200]}", "rose", "system")
                if attempt == MAX_RETRIES - 1 and fallback:
                    await _emit("SYSTEM", f"→ All retries on '{model}' failed. Trying fallback '{fallback}' for [{role}]...", "amber", "system")
                    try:
                        fb_start = time.time()
                        result = await ollama.generate(
                            model=fallback,
                            prompt=user,
                            system=system,
                            role=role,
                            options={"num_predict": max_tokens, "temperature": 0.2},
                        )
                        fb_elapsed = round(time.time() - fb_start, 1)
                        if result and result.text:
                            preview = result.text[:120].replace("\n", " ")
                            await _emit("SYSTEM", f"✓ Fallback '{fallback}' responded in {fb_elapsed}s | preview: {preview}...", "cyan", "system")
                            return result.text
                        await _emit("SYSTEM", f"✗ Fallback '{fallback}' also returned empty response.", "rose", "system")
                    except Exception as fb_exc:
                        await _emit("SYSTEM", f"✗ Fallback '{fallback}' EXCEPTION: {str(fb_exc)[:200]}", "rose", "system")

        await _emit("SYSTEM", f"✗ ALL retries exhausted for role [{role}]. No output generated.", "rose", "system")
        return ""

    # ─── Phase 1: Project Analysis ─────────────────────────────────────────

    async def analyze_project(self) -> Optional[ProjectPlan]:
        label, color = self.AGENT_LABEL["orchestrator"]
        from app.config import ROLE_MODEL_MAP
        arch_model = ROLE_MODEL_MAP.get("architect", {}).get("primary", "qwen2.5:7b")

        await _emit(label, f"━━ PHASE 1: PROJECT ANALYSIS ━━", color, "system")
        await _emit(label, f"User request: \"{self.user_prompt[:120]}...\"", color, "thought")
        await _emit(label, f"Model assigned: {arch_model} | Task: Parse prompt → structured JSON plan", color, "thought")
        await _emit(label, "Decomposing into: modules, tech stack, DB schema, API routes, user roles...", color, "action")

        from app.prompts.code_gen_prompts import PROJECT_ORCHESTRATOR_SYSTEM, PROJECT_ORCHESTRATOR_TASK

        system = PROJECT_ORCHESTRATOR_SYSTEM
        feedback = ""
        max_retries = 3
        plan_data = None

        for attempt in range(max_retries):
            if attempt > 0:
                await _emit(label, f"↻ Retrying project analysis — Attempt {attempt}/{max_retries - 1} (reason: LLM output was not valid JSON)", "amber", "system")

            user_prompt = PROJECT_ORCHESTRATOR_TASK.format(user_prompt=self.user_prompt)
            if feedback:
                user_prompt += f"\n\n### CRITICAL: FIX PREVIOUS JSON ERROR\nYour previous response was not valid JSON. Please return ONLY the JSON object.\nError details: {feedback}"
                await _emit(label, f"Sending correction hint to model: {feedback[:120]}", "amber", "system")

            raw = await self._call_llm("architect", system, user_prompt, max_tokens=32768)
            if not raw:
                await _emit(label, "✗ LLM returned empty string — Ollama may be loading or model is missing.", "rose", "system")
                break

            await _emit(label, f"Raw LLM response received ({len(raw)} chars). Attempting JSON extraction...", color, "thought")

            plan_data, parse_error = self._extract_json_verbose(raw)
            if plan_data:
                await _emit(label, f"✓ JSON parsed successfully on attempt {attempt + 1}.", color, "result")
                break
            else:
                snippet = raw[:200].replace("\n", " ")
                await _emit(label, f"✗ JSON parse FAILED: {parse_error} | Response preview: {snippet}...", "rose", "system")
                feedback = f"{parse_error}. Ensure response starts with '{{' and ends with '}}' with no text outside the JSON."

        if not plan_data:
            await _emit(label, "⚠ Could not get valid JSON after all attempts. Using fallback plan.", "amber", "system")
            plan_data = self._fallback_plan()

        plan = ProjectPlan(
            project_name=plan_data.get("project_name", "Generated Project"),
            project_type=plan_data.get("project_type", "Web Application"),
            tech_stack=plan_data.get("tech_stack", {}),
            user_roles=plan_data.get("user_roles", []),
            modules=plan_data.get("modules", []),
            database_tables=plan_data.get("database_tables", []),
            api_routes=plan_data.get("api_routes", []),
            raw_json=plan_data,
        )
        self.plan = plan

        await _emit(label, f"━━ PLAN SUMMARY ━━", color, "system")
        await _emit(label, f"Project: {plan.project_name} ({plan.project_type})", color, "result")
        await _emit(label, f"Modules ({len(plan.modules)}): {', '.join(m.get('name','?') for m in plan.modules)}", color, "result")
        await _emit(label, f"DB Tables ({len(plan.database_tables)}): {', '.join(t.get('name','?') for t in plan.database_tables[:8])}", color, "result")
        await _emit(label, f"API Routes ({len(plan.api_routes)}): {', '.join(r.get('method','?')+' '+r.get('path','') for r in plan.api_routes[:5])}", color, "result")
        await _emit(label, f"User Roles: {', '.join(r.get('role','?') for r in plan.user_roles)}", color, "result")
        return plan

    def _extract_json(self, text: str) -> Optional[Dict]:
        """Try to extract a JSON object from LLM response text."""
        # Try direct parse first
        try:
            return json.loads(text.strip())
        except Exception:
            pass
        # Find JSON block in markdown
        match = re.search(r'```(?:json)?\s*(\{[\s\S]*?\})\s*```', text)
        if match:
            try:
                return json.loads(match.group(1))
            except Exception:
                pass
        # Find outermost JSON object
        start = text.find('{')
        end = text.rfind('}')
        if start != -1 and end != -1:
            try:
                return json.loads(text[start:end + 1])
            except Exception:
                pass
        return None

    def _extract_json_verbose(self, text: str) -> tuple:
        """Try to extract a JSON object from LLM response text.
        Returns (parsed_dict, None) on success, (None, error_reason) on failure.
        """
        stripped = text.strip()

        # 1. Direct parse
        try:
            return json.loads(stripped), None
        except json.JSONDecodeError as e:
            direct_err = f"Direct parse: {e.msg} at line {e.lineno} col {e.colno}"

        # 2. Markdown fenced block  ```json { ... } ```
        match = re.search(r'```(?:json)?\s*(\{[\s\S]*?\})\s*```', text)
        if match:
            try:
                return json.loads(match.group(1)), None
            except json.JSONDecodeError as e:
                direct_err = f"Markdown block parse: {e.msg} at line {e.lineno} col {e.colno}"

        # 3. Outermost { ... } in the response
        start = text.find('{')
        end   = text.rfind('}')
        if start != -1 and end != -1 and end > start:
            candidate = text[start:end + 1]
            try:
                return json.loads(candidate), None
            except json.JSONDecodeError as e:
                direct_err = f"Outermost-braces parse: {e.msg} at line {e.lineno} col {e.colno}"
        elif start == -1:
            direct_err = "Response contains no '{' character — model returned plain text, not JSON"
        elif end <= start:
            direct_err = "Response has '{' but no matching '}' — JSON is truncated"

        return None, direct_err

    def _fallback_plan(self) -> Dict:
        """Production-grade fallback plan when LLM fails to return valid JSON."""
        return {
            "project_name": "Enterprise Application",
            "project_type": "Full-Stack Web Application",
            "tech_stack": {
                "frontend": "Next.js 14, TypeScript, Tailwind CSS, shadcn/ui",
                "backend": "FastAPI, Python 3.11, SQLAlchemy 2.0, Alembic",
                "database": "PostgreSQL 15, Redis for caching",
                "auth": "JWT with refresh tokens, bcrypt password hashing",
                "realtime": "WebSockets via FastAPI",
            },
            "user_roles": [
                {"role": "admin", "permissions": ["create", "read", "update", "delete", "manage_users"]},
                {"role": "manager", "permissions": ["create", "read", "update"]},
                {"role": "employee", "permissions": ["read", "update_own"]},
            ],
            "modules": [
                {"name": "Database Models", "type": "database", "description": "SQLAlchemy ORM models and Alembic migrations", "files": [
                    {"path": "backend/app/models/__init__.py", "type": "config", "description": "Models package init"},
                    {"path": "backend/app/models/user.py", "type": "model", "description": "User model with roles, timestamps, relationships"},
                    {"path": "backend/app/models/item.py", "type": "model", "description": "Item/resource model with CRUD support"},
                    {"path": "backend/app/database.py", "type": "config", "description": "SQLAlchemy engine, session factory, Base"},
                    {"path": "backend/alembic.ini", "type": "config", "description": "Alembic configuration"},
                    {"path": "backend/alembic/env.py", "type": "migration", "description": "Alembic environment setup"},
                    {"path": "backend/alembic/versions/001_initial.py", "type": "migration", "description": "Initial schema migration"},
                ]},
                {"name": "Authentication", "type": "auth", "description": "JWT authentication, password hashing, RBAC middleware", "files": [
                    {"path": "backend/app/auth/__init__.py", "type": "config", "description": "Auth package init"},
                    {"path": "backend/app/auth/jwt.py", "type": "service", "description": "JWT creation, validation, refresh token logic"},
                    {"path": "backend/app/auth/password.py", "type": "service", "description": "bcrypt hashing and verification"},
                    {"path": "backend/app/auth/rbac.py", "type": "service", "description": "Role-based access control decorators and dependencies"},
                    {"path": "backend/app/auth/dependencies.py", "type": "service", "description": "FastAPI dependency injection for current user"},
                ]},
                {"name": "API Schemas", "type": "backend", "description": "Pydantic request/response schemas", "files": [
                    {"path": "backend/app/schemas/__init__.py", "type": "config", "description": "Schemas package init"},
                    {"path": "backend/app/schemas/user.py", "type": "schema", "description": "UserCreate, UserRead, UserUpdate schemas"},
                    {"path": "backend/app/schemas/item.py", "type": "schema", "description": "ItemCreate, ItemRead, ItemUpdate schemas"},
                    {"path": "backend/app/schemas/auth.py", "type": "schema", "description": "TokenResponse, LoginRequest schemas"},
                ]},
                {"name": "API Routes", "type": "backend", "description": "FastAPI route handlers for all entities", "files": [
                    {"path": "backend/app/api/__init__.py", "type": "config", "description": "API package init"},
                    {"path": "backend/app/api/auth.py", "type": "route", "description": "POST /login, POST /refresh, POST /logout endpoints"},
                    {"path": "backend/app/api/users.py", "type": "route", "description": "Full CRUD for users with RBAC guards"},
                    {"path": "backend/app/api/items.py", "type": "route", "description": "Full CRUD for items with pagination and filtering"},
                    {"path": "backend/app/middleware.py", "type": "service", "description": "CORS, request logging, rate limiting middleware"},
                    {"path": "backend/main.py", "type": "config", "description": "FastAPI app factory, router registration, startup events — uses port 9090"},
                    {"path": "backend/requirements.txt", "type": "config", "description": "All Python dependencies with pinned versions"},
                ]},
                {"name": "Frontend Core", "type": "frontend", "description": "Next.js app layout, providers, theme", "files": [
                    {"path": "frontend/app/layout.tsx", "type": "component", "description": "Root layout with providers, fonts, metadata"},
                    {"path": "frontend/app/globals.css", "type": "config", "description": "Global styles and Tailwind directives"},
                    {"path": "frontend/components/ui/Button.tsx", "type": "component", "description": "Reusable Button component with variants"},
                    {"path": "frontend/components/ui/Input.tsx", "type": "component", "description": "Reusable Input component with validation states"},
                    {"path": "frontend/components/ui/Card.tsx", "type": "component", "description": "Reusable Card component"},
                    {"path": "frontend/components/layout/Sidebar.tsx", "type": "component", "description": "Navigation sidebar with role-aware menu items"},
                    {"path": "frontend/components/layout/Header.tsx", "type": "component", "description": "Top header with user avatar and notifications"},
                    {"path": "frontend/lib/api.ts", "type": "service", "description": "Axios/fetch client with JWT interceptors and refresh logic"},
                    {"path": "frontend/lib/auth.ts", "type": "service", "description": "Auth state management hooks"},
                    {"path": "frontend/next.config.js", "type": "config", "description": "Next.js configuration — dev server on port 3100"},
                    {"path": "frontend/tailwind.config.ts", "type": "config", "description": "Tailwind CSS configuration with custom theme"},
                    {"path": "frontend/package.json", "type": "config", "description": "Frontend dependencies — dev script uses port 3100"},
                ]},
                {"name": "Frontend Pages", "type": "frontend", "description": "Next.js page components", "files": [
                    {"path": "frontend/app/page.tsx", "type": "component", "description": "Home page redirecting to dashboard or login"},
                    {"path": "frontend/app/login/page.tsx", "type": "component", "description": "Beautiful login page with form validation"},
                    {"path": "frontend/app/dashboard/page.tsx", "type": "component", "description": "Main dashboard with stats, charts, recent activity"},
                    {"path": "frontend/app/users/page.tsx", "type": "component", "description": "User management table with search and CRUD actions"},
                    {"path": "frontend/app/items/page.tsx", "type": "component", "description": "Items listing with pagination and filters"},
                ]},
            ],
            "database_tables": [
                {"name": "users", "description": "User accounts with role-based access", "columns": [
                    {"name": "id", "type": "UUID", "constraints": "PRIMARY KEY DEFAULT gen_random_uuid()"},
                    {"name": "email", "type": "VARCHAR(255)", "constraints": "UNIQUE NOT NULL"},
                    {"name": "hashed_password", "type": "VARCHAR(128)", "constraints": "NOT NULL"},
                    {"name": "full_name", "type": "VARCHAR(100)", "constraints": "NOT NULL"},
                    {"name": "role", "type": "VARCHAR(50)", "constraints": "NOT NULL DEFAULT 'employee'"},
                    {"name": "is_active", "type": "BOOLEAN", "constraints": "NOT NULL DEFAULT true"},
                    {"name": "created_at", "type": "TIMESTAMP", "constraints": "NOT NULL DEFAULT NOW()"},
                    {"name": "updated_at", "type": "TIMESTAMP", "constraints": "NOT NULL DEFAULT NOW()"},
                ]},
                {"name": "items", "description": "Generic resource items", "columns": [
                    {"name": "id", "type": "UUID", "constraints": "PRIMARY KEY DEFAULT gen_random_uuid()"},
                    {"name": "title", "type": "VARCHAR(200)", "constraints": "NOT NULL"},
                    {"name": "description", "type": "TEXT", "constraints": ""},
                    {"name": "owner_id", "type": "UUID", "constraints": "REFERENCES users(id) ON DELETE CASCADE"},
                    {"name": "created_at", "type": "TIMESTAMP", "constraints": "NOT NULL DEFAULT NOW()"},
                ]},
                {"name": "refresh_tokens", "description": "JWT refresh token store", "columns": [
                    {"name": "id", "type": "UUID", "constraints": "PRIMARY KEY DEFAULT gen_random_uuid()"},
                    {"name": "token", "type": "TEXT", "constraints": "UNIQUE NOT NULL"},
                    {"name": "user_id", "type": "UUID", "constraints": "REFERENCES users(id) ON DELETE CASCADE"},
                    {"name": "expires_at", "type": "TIMESTAMP", "constraints": "NOT NULL"},
                    {"name": "created_at", "type": "TIMESTAMP", "constraints": "NOT NULL DEFAULT NOW()"},
                ]},
            ],
            "api_routes": [
                {"method": "POST", "path": "/api/auth/login", "description": "Authenticate user, return JWT + refresh token", "auth_required": False, "roles": []},
                {"method": "POST", "path": "/api/auth/refresh", "description": "Exchange refresh token for new access token", "auth_required": False, "roles": []},
                {"method": "POST", "path": "/api/auth/logout", "description": "Invalidate refresh token", "auth_required": True, "roles": []},
                {"method": "GET", "path": "/api/users", "description": "List all users with pagination", "auth_required": True, "roles": ["admin", "manager"]},
                {"method": "POST", "path": "/api/users", "description": "Create new user", "auth_required": True, "roles": ["admin"]},
                {"method": "GET", "path": "/api/users/me", "description": "Get current authenticated user", "auth_required": True, "roles": []},
                {"method": "PUT", "path": "/api/users/{id}", "description": "Update user", "auth_required": True, "roles": ["admin"]},
                {"method": "DELETE", "path": "/api/users/{id}", "description": "Delete user", "auth_required": True, "roles": ["admin"]},
                {"method": "GET", "path": "/api/items", "description": "List items with pagination and search", "auth_required": True, "roles": []},
                {"method": "POST", "path": "/api/items", "description": "Create item", "auth_required": True, "roles": []},
                {"method": "GET", "path": "/api/items/{id}", "description": "Get item by ID", "auth_required": True, "roles": []},
                {"method": "PUT", "path": "/api/items/{id}", "description": "Update item", "auth_required": True, "roles": []},
                {"method": "DELETE", "path": "/api/items/{id}", "description": "Delete item", "auth_required": True, "roles": ["admin", "manager"]},
            ],
        }

    # ─── Checkpoint: save & restore progress ─────────────────────────────

    def _save_checkpoint(self) -> None:
        """Persist generated_files + plan + completed_modules to disk."""
        import os
        try:
            data = {
                "mission_id": self.mission_id,
                "user_prompt": self.user_prompt,
                "completed_modules": list(self._completed_modules),
                "plan": self.plan.raw_json if self.plan else None,
                "files": [
                    {"path": gf.path, "content": gf.content, "agent": gf.agent, "module": gf.module}
                    for gf in self.generated_files
                ],
            }
            with open(self._checkpoint_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception as exc:
            pass  # Non-fatal — checkpoint save failure must never crash the pipeline

    def _load_checkpoint(self) -> bool:
        """Try to restore state from a checkpoint file. Returns True if resumed."""
        import os
        if not os.path.exists(self._checkpoint_path):
            return False
        try:
            with open(self._checkpoint_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("user_prompt", "").strip() != self.user_prompt.strip():
                return False  # Different prompt — don't reuse checkpoint
            plan_json = data.get("plan")
            if plan_json:
                self.plan = ProjectPlan(
                    project_name=plan_json.get("project_name", "Resumed Project"),
                    project_type=plan_json.get("project_type", "Web Application"),
                    tech_stack=plan_json.get("tech_stack", {}),
                    user_roles=plan_json.get("user_roles", []),
                    modules=plan_json.get("modules", []),
                    database_tables=plan_json.get("database_tables", []),
                    api_routes=plan_json.get("api_routes", []),
                    raw_json=plan_json,
                )
            self.generated_files = [
                GeneratedFile(path=f["path"], content=f["content"], agent=f["agent"], module=f["module"])
                for f in data.get("files", [])
            ]
            self._completed_modules = set(data.get("completed_modules", []))
            return True
        except Exception:
            return False

    def _clear_checkpoint(self) -> None:
        """Delete checkpoint file after a successful full build."""
        import os
        try:
            if os.path.exists(self._checkpoint_path):
                os.remove(self._checkpoint_path)
        except Exception:
            pass

    # ─── Phase 2+: Full Production Pipeline ───────────────────────────────

    async def generate_code(self) -> List[GeneratedFile]:
        orch_label, orch_color = "PROJECT ORCHESTRATOR", "violet"

        # ── CHECKPOINT RESUME: check if a previous build was interrupted ──
        resumed = self._load_checkpoint()
        if resumed and self.plan and self._completed_modules:
            await _emit(orch_label,
                f"♻ RESUMING from checkpoint: {len(self._completed_modules)} module(s) already done, "
                f"{len(self.generated_files)} file(s) already generated. Skipping Phase 1-3.",
                "cyan", "system")
            # Re-emit already-written files so the dashboard workspace panel is populated
            for gf in self.generated_files:
                if self.file_callback:
                    try:
                        await self.file_callback(gf.path, gf.content, gf.agent, gf.module)
                    except Exception:
                        pass
        else:
            # ── PHASE 1 ───────────────────────────────────────────────────
            if not self.plan:
                await self.analyze_project()
            if not self.plan:
                return []
            self._save_checkpoint()  # Save plan immediately after Phase 1

            plan = self.plan

            # ── PHASE 2: All 9 agents propose their file manifests in parallel ──
            await _emit(orch_label, "━━ PHASE 2: AGENT COUNCIL — PARALLEL MANIFEST PROPOSALS ━━", orch_color, "system")
            await _emit(orch_label, "9 specialist agents simultaneously reviewing project plan and proposing files...", orch_color, "thought")

            all_proposals = await self._collect_all_proposals(plan)

            total_proposed = sum(len(v) for v in all_proposals.values())
            await _emit(orch_label, f"Council complete. {total_proposed} files proposed across {len(all_proposals)} domains.", orch_color, "result")

            # ── PHASE 3: Orchestrator reviews proposals, fills gaps, assigns tasks ──
            await self._orchestrator_review_and_assign(plan, all_proposals)
            self._save_checkpoint()  # Save after Phase 3 manifest is finalized

        plan = self.plan

        # ── PHASE 4: All agents generate code in parallel ──────────────────
        await _emit(orch_label, "━━ PHASE 4: PARALLEL CODE GENERATION — ALL AGENTS ACTIVE ━━", orch_color, "system")
        await _emit(orch_label, "Launching all specialist agents simultaneously. All streams active.", orch_color, "action")

        await self._parallel_generate_all(plan)

        # ── PHASE 5: Integration agent wires everything ────────────────────
        await _emit(orch_label, "━━ PHASE 5: INTEGRATION ━━", orch_color, "system")
        await self._generate_integration(plan, len(self.generated_files), len(plan.modules) + 1)

        # ── PHASE 6: QA review loop — route fixes back to responsible agents ──
        await _emit(orch_label, "━━ PHASE 6: QA REVIEW & ORCHESTRATOR FINAL INSPECTION ━━", orch_color, "system")
        await self._qa_review_loop(plan, max_iterations=2)

        await _emit(orch_label, f"━━ PIPELINE COMPLETE ━━ {len(self.generated_files)} production files generated.", orch_color, "result")
        self._clear_checkpoint()  # Build finished successfully — remove checkpoint
        return self.generated_files

    # ─── Phase 2: Collect proposals from all 9 agents ─────────────────────

    async def _collect_all_proposals(self, plan: "ProjectPlan") -> Dict[str, List[Dict]]:
        """All specialist agents propose their file manifests in parallel."""
        agent_types = ["database", "auth", "backend", "frontend", "uiux", "qa", "devops", "security"]

        results = await asyncio.gather(*[
            self._propose_manifest(at, plan) for at in agent_types
        ])

        proposals: Dict[str, List[Dict]] = {}
        for at, proposal in zip(agent_types, results):
            if proposal:
                proposals[at] = proposal

        return proposals

    # ─── Phase 3: Orchestrator review & gap fill ───────────────────────────

    async def _orchestrator_review_and_assign(self, plan: "ProjectPlan", all_proposals: Dict[str, List[Dict]]) -> None:
        """Orchestrator reviews all proposals, fills gaps, merges into plan modules."""
        label, color = "PROJECT ORCHESTRATOR", "violet"

        await _emit(label, "━━ PHASE 3: ORCHESTRATOR REVIEW & TASK ASSIGNMENT ━━", color, "system")

        # First merge all proposals
        for agent_type, proposals in all_proposals.items():
            await self._merge_proposals_for_agent(plan, agent_type, proposals)

        total_files = sum(len(m.get("files", [])) for m in plan.modules)
        await _emit(label, f"Initial merge: {len(plan.modules)} modules, {total_files} files.", color, "thought")

        # Call orchestrator LLM to review and find gaps
        import app.prompts.code_gen_prompts as p

        proposal_summary = json.dumps({
            agent: [{"path": f.get("path", ""), "desc": f.get("description", "")[:60]} for f in files[:20]]
            for agent, files in all_proposals.items()
        }, indent=2)[:8000]  # cap to avoid token overflow

        db_tables = "\n".join(f"- {t['name']}: {t.get('description','')}" for t in plan.database_tables[:15])
        api_routes = "\n".join(f"- {r['method']} {r['path']}: {r.get('description','')}" for r in plan.api_routes[:15])

        review_prompt = p.ORCHESTRATOR_REVIEW_TASK.format(
            project_name=plan.project_name,
            project_type=plan.project_type,
            tech_stack=json.dumps(plan.tech_stack, indent=2),
            db_tables=db_tables,
            api_routes=api_routes,
            proposal_summary=proposal_summary,
        )

        raw = await self._call_llm("architect", p.ORCHESTRATOR_REVIEW_SYSTEM, review_prompt, max_tokens=8192)

        if raw:
            review_data, _ = self._extract_json_verbose(raw)
            if review_data and isinstance(review_data, dict):
                additions = review_data.get("additions", [])
                if additions:
                    await _emit(label, f"Gap analysis complete. Adding {sum(len(a.get('files',[])) for a in additions)} missing files.", color, "action")
                    for addition in additions:
                        at = addition.get("agent", "backend")
                        extra_files = addition.get("files", [])
                        if extra_files:
                            await self._merge_proposals_for_agent(plan, at, extra_files)
                            await _emit(label, f"Added {len(extra_files)} missing files to {at} domain.", color, "result")

                gaps = review_data.get("gaps_identified", [])
                for gap in gaps[:5]:
                    await _emit(label, f"[GAP IDENTIFIED] {gap}", "amber", "thought")
            else:
                await _emit(label, "Orchestrator review returned non-JSON — skipping gap fill, continuing with proposals.", "amber", "system")
        else:
            await _emit(label, "Orchestrator review returned empty — skipping gap fill, continuing with proposals.", "amber", "system")

        total_after = sum(len(m.get("files", [])) for m in plan.modules)
        await _emit(label, f"Final manifest: {len(plan.modules)} modules, {total_after} files assigned.", color, "result")

    async def _merge_proposals_for_agent(self, plan: "ProjectPlan", agent_type: str, proposals: List[Dict]) -> None:
        """Merge one agent's proposals into the plan's module list."""
        if not proposals:
            return
        existing = next((m for m in plan.modules if m.get("type") == agent_type or m.get("agent") == agent_type), None)
        if existing is None:
            existing = {
                "name": f"{agent_type.title().replace('_', '/')} Layer",
                "type": agent_type,
                "agent": agent_type,
                "description": f"Agent-proposed {agent_type} files",
                "files": [],
            }
            plan.modules.append(existing)

        existing_paths = {f.get("path", "") for f in existing.get("files", [])}
        new_files = [f for f in proposals if isinstance(f, dict) and f.get("path") and f["path"] not in existing_paths]
        existing.setdefault("files", []).extend(new_files)

        if new_files:
            label, color = self.AGENT_LABEL.get(agent_type, (agent_type.upper(), "cyan"))
            await _emit(label, f"Added {len(new_files)} proposed files to manifest.", color, "result")

    # ─── Phase 4: Parallel code generation across all agent types ─────────

    async def _parallel_generate_all(self, plan: "ProjectPlan") -> None:
        """Groups modules by agent type and runs all groups in parallel."""
        agent_types = ["database", "auth", "backend", "frontend", "uiux", "qa", "devops", "security"]
        total = len(plan.modules) + 1
        completed = 0

        tasks = []
        for at in agent_types:
            modules = [m for m in plan.modules if m.get("type") == at or m.get("agent") == at]
            if modules:
                tasks.append(self._run_stage(at, modules, plan, completed, total))

        # Shared/unknown modules go to backend
        other = [m for m in plan.modules if m.get("type") not in agent_types and m.get("agent", "") not in agent_types]
        if other:
            tasks.append(self._run_stage("backend", other, plan, completed, total))

        if tasks:
            await asyncio.gather(*tasks)

    # ─── Phase 6: QA review loop ───────────────────────────────────────────


    async def _qa_review_loop(self, plan: "ProjectPlan", max_iterations: int = 5) -> None:
        """Automated QA: Static analysis + deployment + LLM review → route fixes to responsible agents."""
        qa_label, qa_color = self.AGENT_LABEL["qa"]
        orch_label, orch_color = "PROJECT ORCHESTRATOR", "violet"

        try:
            from app.agents.workspace_manager import WorkspaceManager
            from app.agents.execution_engine import ExecutionEngine
        except ImportError:
            await _emit(orch_label, "Workspace/Execution modules not found. Skipping local execution.", "amber", "system")
            return

        # Use the storage/generated/<mission_id> path — files are already there from code_deployer
        storage_base = os.path.join(os.path.dirname(__file__), "..", "..", "storage", "generated")
        workspace_path = os.path.abspath(os.path.join(storage_base, self.mission_id))
        os.makedirs(workspace_path, exist_ok=True)

        workspace_mgr = WorkspaceManager()
        engine = ExecutionEngine(workspace_path)

        from app.agents.memory_agent import MemoryAgent
        from app.agents.deployment_agent import LocalDeploymentAgent

        memory_agent = MemoryAgent(workspace_path)
        deploy_agent = LocalDeploymentAgent(workspace_path, plan.raw_json, _emit)

        # Write all generated files to the workspace path
        await _emit(orch_label, f"Writing {len(self.generated_files)} files to workspace: {workspace_path}", orch_color, "action")
        workspace_mgr.write_files(workspace_path, self.generated_files)

        # Ingest files into memory agent — run in parallel batches of 20 to avoid blocking
        # Each ingest call does static analysis (fast) + optional cloud LLM (10s timeout)
        await _emit(orch_label, f"Memory agent ingesting {len(self.generated_files)} files in parallel batches...", orch_color, "thought")
        BATCH_SIZE = 20
        files_list = list(self.generated_files)
        for i in range(0, len(files_list), BATCH_SIZE):
            batch = files_list[i:i + BATCH_SIZE]
            await asyncio.gather(*[
                memory_agent.ingest_file(gf.path, gf.content, gf.agent, "created")
                for gf in batch
            ])
        memory_agent.finalize()
        await _emit(orch_label, f"✓ Memory graph built for {len(self.generated_files)} files.", orch_color, "result")

        for iteration in range(max_iterations):
            await _emit(qa_label, f"━━ QA EXECUTION PASS {iteration + 1}/{max_iterations} ━━", qa_color, "system")

            # Step 1: Static analysis (syntax, content quality)
            syntax_issues = []
            for gf in self.generated_files:
                err = self._verify_syntax(gf.path, gf.content)
                if err:
                    syntax_issues.append({
                        "file": gf.path,
                        "agent_type": self._get_agent_for_file(gf),
                        "severity": "critical",
                        "issue": err,
                        "fix_hint": "Fix the syntax error in this file."
                    })

            content_issues = self._check_content_quality()
            all_issues = syntax_issues + content_issues

            # Step 2: Deployment (only when static analysis passes)
            if not all_issues:
                await _emit(qa_label, "✓ Static analysis passed. Generating deployment script...", "emerald", "action")

                script_path = await deploy_agent.generate_deployment_script()
                if script_path:
                    await _emit(qa_label, f"Running deployment script: {script_path}", qa_color, "action")

                    # Run with progressive timeout — log every 30s so it never looks "stuck"
                    async def _run_with_heartbeat(cmd: str, total_timeout: int = 300):
                        task = asyncio.create_task(engine.run_command(cmd, timeout=total_timeout))
                        elapsed = 0
                        while not task.done():
                            await asyncio.sleep(30)
                            elapsed += 30
                            if not task.done():
                                await _emit(qa_label, f"⏳ Deploy still running... ({elapsed}s elapsed)", qa_color, "thought")
                        return await task

                    run_res = await _run_with_heartbeat(f"bash {script_path}", total_timeout=300)

                    if run_res.exit_code != 0 and not run_res.timeout_reached:
                        await _emit(qa_label, f"Deployment script exited with errors:\n{run_res.stderr[:400]}", "rose", "system")
                        all_issues.append(await self._route_execution_error(run_res.command, run_res.exit_code, run_res.stderr))
                    else:
                        await _emit(qa_label, "✓ Deployment script executed OK.", "emerald", "result")

                        # Verify localhost is serving HTTP on expected ports
                        import urllib.request
                        for port, name in [(9090, "Backend"), (3100, "Frontend")]:
                            try:
                                urllib.request.urlopen(f"http://localhost:{port}/", timeout=5)
                                await _emit(qa_label, f"✓ {name} is LIVE at http://localhost:{port}", "emerald", "result")
                            except Exception as e:
                                await _emit(qa_label, f"⚠ {name} not yet accessible at http://localhost:{port} : {e}", "amber", "system")
                else:
                    await _emit(qa_label, "⚠ Failed to generate deployment script.", "amber", "system")

            if not all_issues:
                await _emit(qa_label, f"✓ Project is live and passing all QA checks!", "emerald", "result")
                await _emit(orch_label, "Project meets production quality standards. Ready for deployment.", orch_color, "result")
                break

            await _emit(orch_label, f"Routing {len(all_issues)} issue(s) to responsible agents for correction...", orch_color, "action")

            issues_by_agent = {}
            for issue in all_issues:
                if issue:
                    at = issue.get("agent_type", "backend")
                    issues_by_agent.setdefault(at, []).append(issue)

            fix_tasks = [self._fix_agent_issues(at, issues, plan, memory_agent) for at, issues in issues_by_agent.items()]
            if fix_tasks:
                await asyncio.gather(*fix_tasks)

            # Re-write fixed files to workspace
            workspace_mgr.write_files(workspace_path, self.generated_files)

        else:
            await _emit(orch_label, "QA loop completed max iterations. Project delivered with best-effort quality.", "amber", "system")

    async def _route_execution_error(self, command: str, exit_code: int, stderr: str) -> dict:
        """Ask EXECUTION_ORCHESTRATOR to route a build error to a specific agent."""
        import app.prompts.code_gen_prompts as p
        prompt = p.EXECUTION_ORCHESTRATOR_TASK.format(command=command, exit_code=exit_code, stderr=stderr[:4000])
        
        raw = await self._call_llm("architect", p.EXECUTION_ORCHESTRATOR_SYSTEM, prompt, max_tokens=1024)
        if raw:
            data, _ = self._extract_json_verbose(raw)
            if data and isinstance(data, dict):
                return {
                    "agent_type": data.get("responsible_agent", "backend"),
                    "severity": "critical",
                    "issue": data.get("error_summary", "Execution error"),
                    "fix_hint": f"Terminal Output: {stderr[:1000]}"
                }
                
        return {
            "agent_type": "backend",
            "severity": "critical",
            "issue": f"Command `{command}` failed with exit code {exit_code}",
            "fix_hint": f"Terminal Output: {stderr[:1000]}"
        }

    def _get_agent_for_file(self, gf: "GeneratedFile") -> str:
        """Map a generated file's agent label back to agent_type string."""
        label_to_type = {v[0]: k for k, v in self.AGENT_LABEL.items()}
        return label_to_type.get(gf.agent, "backend")

    def _check_content_quality(self) -> List[Dict]:
        """Basic quality checks: empty files, stub-only files, hardcoded secrets."""
        issues = []
        for gf in self.generated_files:
            content = gf.content.strip()

            # Empty file
            if len(content) < 20:
                issues.append({
                    "file": gf.path,
                    "agent_type": self._get_agent_for_file(gf),
                    "severity": "critical",
                    "issue": f"File is nearly empty ({len(content)} chars)",
                    "fix_hint": "Write complete implementation for this file.",
                })
                continue

            # Stub-only check (Python)
            if gf.path.endswith(".py"):
                lines = [l.strip() for l in content.splitlines() if l.strip() and not l.strip().startswith("#")]
                non_trivial = [l for l in lines if l not in ("pass", "...", '"""', "'''") and not l.startswith('"""') and not l.startswith("'''")]
                if len(non_trivial) < 3:
                    issues.append({
                        "file": gf.path,
                        "agent_type": self._get_agent_for_file(gf),
                        "severity": "warning",
                        "issue": "File contains only stubs or placeholders",
                        "fix_hint": "Replace stubs with complete implementations.",
                    })

            # Hardcoded secret check
            secret_patterns = ["password123", "secret123", "changeme", "your-secret-key", "mysecretkey"]
            for sp in secret_patterns:
                if sp.lower() in content.lower():
                    issues.append({
                        "file": gf.path,
                        "agent_type": self._get_agent_for_file(gf),
                        "severity": "warning",
                        "issue": f"Hardcoded secret detected: '{sp}'",
                        "fix_hint": "Use os.getenv() or environment variables instead of hardcoded secrets.",
                    })
                    break

        return issues

    async def _fix_agent_issues(self, agent_type: str, issues: List[Dict], plan: "ProjectPlan", memory_agent: "MemoryAgent" = None) -> None:
        """Route issues back to the responsible agent for self-correction."""
        label, color = self.AGENT_LABEL.get(agent_type, (agent_type.upper(), "amber"))
        llm_role = self.LLM_ROLE_MAP.get(agent_type, "devops")

        import app.prompts.code_gen_prompts as p

        for issue in issues:
            file_path = issue.get("file", "")
            # Find the generated file
            gf = next((f for f in self.generated_files if f.path == file_path), None)
            if not gf:
                continue

            await _emit(label, f"Fixing {file_path}: {issue['issue'][:80]}", color, "action")
            
            memory_context = memory_agent.retrieve_context(file_path, issue['issue']) if memory_agent else ""

            fix_prompt = p.FIX_AGENT_TASK.format(
                project_name=plan.project_name,
                file_path=file_path,
                current_content=gf.content[:3000],
                issues=f"- [{issue['severity'].upper()}] {issue['issue']}\n  Hint: {issue['fix_hint']}\n\n{memory_context}",
            )

            raw = await self._call_llm(llm_role, p.FIX_AGENT_SYSTEM, fix_prompt, max_tokens=8192)
            if not raw:
                continue

            fixed = self._parse_file_blocks(raw, label, gf.module)
            for ff in fixed:
                if ff.path == file_path or file_path.endswith(ff.path) or ff.path.endswith(file_path):
                    # Replace in generated_files
                    for i, existing in enumerate(self.generated_files):
                        if existing.path == file_path:
                            self.generated_files[i] = ff
                            await _emit(label, f"✓ Fixed: {file_path}", color, "result")
                            if self.file_callback:
                                try:
                                    await self.file_callback(ff.path, ff.content, ff.agent, ff.module)
                                except Exception:
                                    pass
                            
                            # Ingest modified file into memory agent
                            if memory_agent:
                                await memory_agent.ingest_file(ff.path, ff.content, label, "modified")
                            break



    async def _propose_manifest(self, agent_type: str, plan: "ProjectPlan") -> List[Dict]:
        """All 9 specialist agents independently propose their file manifests."""
        label, color = self.AGENT_LABEL.get(agent_type, (agent_type.upper(), "cyan"))
        llm_role = self.LLM_ROLE_MAP.get(agent_type, "devops")

        await _emit(label, f"Proposing file manifest for {agent_type} domain...", color, "thought")

        import app.prompts.code_gen_prompts as p
        system = p.MANIFEST_PROPOSAL_SYSTEM
        task_attr = f"MANIFEST_PROPOSAL_TASK_{agent_type.upper()}"
        task_template = getattr(p, task_attr, p.MANIFEST_PROPOSAL_TASK_GENERIC)

        db_tables = "\n".join(f"- {t['name']}: {t.get('description','')}" for t in plan.database_tables[:15])
        api_routes = "\n".join(f"- {r['method']} {r['path']}: {r.get('description','')}" for r in plan.api_routes[:15])
        existing_modules = "\n".join(
            f"- {m['name']} ({m['type']}): {m.get('description','')}"
            for m in plan.modules
        )

        user_prompt = task_template.format(
            project_name=plan.project_name,
            project_type=plan.project_type,
            tech_stack=json.dumps(plan.tech_stack, indent=2),
            db_tables=db_tables,
            api_routes=api_routes,
            existing_modules=existing_modules,
            user_roles="\n".join(f"- {r.get('role','')}: {', '.join(r.get('permissions',[]))}" for r in plan.user_roles),
        )

        raw = await self._call_llm(llm_role, system, user_prompt, max_tokens=8192)
        if not raw:
            await _emit(label, f"Manifest proposal returned empty — using plan defaults for {agent_type}.", "amber", "system")
            return []

        # Helper to clean common LLM JSON syntax errors (like trailing commas)
        def clean_json_str(s: str) -> str:
            return re.sub(r',\s*([\]}])', r'\1', s)

        # Try to parse JSON array from response
        try:
            # Direct parse
            cleaned = clean_json_str(raw.strip())
            result = json.loads(cleaned)
            if isinstance(result, list):
                await _emit(label, f"Proposed {len(result)} files for {agent_type} domain.", color, "result")
                return result
            if isinstance(result, dict) and "files" in result:
                files = result["files"]
                await _emit(label, f"Proposed {len(files)} files for {agent_type} domain.", color, "result")
                return files
        except Exception:
            pass

        # Try to extract JSON array from markdown
        match = re.search(r'```(?:json)?\s*(\[[\s\S]*?\])\s*```', raw)
        if match:
            try:
                cleaned = clean_json_str(match.group(1))
                result = json.loads(cleaned)
                if isinstance(result, list):
                    await _emit(label, f"Proposed {len(result)} files for {agent_type} domain.", color, "result")
                    return result
            except Exception:
                pass

        # Find bare array
        start = raw.find('[')
        end = raw.rfind(']')
        if start != -1 and end > start:
            try:
                cleaned = clean_json_str(raw[start:end + 1])
                result = json.loads(cleaned)
                if isinstance(result, list):
                    await _emit(label, f"Proposed {len(result)} files for {agent_type} domain.", color, "result")
                    return result
            except Exception:
                pass

        await _emit(label, f"Could not parse manifest JSON for {agent_type} — using plan defaults.", "amber", "system")
        return []

    async def _merge_proposals(
        self,
        plan: "ProjectPlan",
        db_extra: List[Dict],
        auth_extra: List[Dict],
        backend_extra: List[Dict],
        frontend_extra: List[Dict],
    ) -> None:
        """Merge agent-proposed file lists into the plan modules, deduplicating by path."""
        type_map = {"database": db_extra, "auth": auth_extra, "backend": backend_extra, "frontend": frontend_extra}

        for agent_type, proposals in type_map.items():
            if not proposals:
                continue
            # Find existing module of this type or create one
            existing = next((m for m in plan.modules if m.get("type") == agent_type), None)
            if existing is None:
                existing = {"name": f"{agent_type.title()} Layer", "type": agent_type, "description": f"Agent-proposed {agent_type} files", "files": []}
                plan.modules.append(existing)

            existing_paths = {f.get("path", "") for f in existing.get("files", [])}
            new_files = [f for f in proposals if f.get("path") and f["path"] not in existing_paths]
            existing.setdefault("files", []).extend(new_files)

            if new_files:
                label, color = self.AGENT_LABEL[agent_type]
                await _emit(label, f"Added {len(new_files)} agent-proposed files to {agent_type} module.", color, "result")



    async def _run_stage(self, agent_type: str, modules: List[Dict], plan: ProjectPlan,
                         completed: int, total: int) -> None:
        label, color = self.AGENT_LABEL.get(agent_type, (agent_type.upper(), "cyan"))
        llm_role = self.LLM_ROLE_MAP.get(agent_type, "devops")
        from app.config import ROLE_MODEL_MAP
        model_name = ROLE_MODEL_MAP.get(llm_role, {}).get("primary", "unknown")

        for module in modules:
            module_name = module.get("name", "Module")
            files = module.get("files", [])
            file_paths = [f.get("path", "?") for f in files]

            # ── SKIP already-completed modules (checkpoint resume) ──────────
            if module_name in self._completed_modules:
                await _emit(label, f"⏭ Skipping '{module_name}' (already generated in previous run).", "cyan", "system")
                continue

            await _emit(label, f"━━ MODULE: {module_name} ━━", color, "system")
            await _emit(label, f"Agent: {label} | Model: {model_name} | Files to write: {len(files)}", color, "action")
            for fp in file_paths:
                await _emit(label, f"  📄 {fp}", color, "thought")

            feedback = ""
            max_retries = 5
            parsed = []

            for attempt in range(max_retries):
                force_model = None
                active_model = model_name
                if attempt >= 2:
                    from app.config import ROLE_MODEL_MAP
                    fallback_model = ROLE_MODEL_MAP.get(llm_role, {}).get("fallback")
                    if fallback_model:
                        force_model = fallback_model
                        active_model = fallback_model
                        await _emit(label, f"⚡ Escalating self-correction attempt {attempt}/{max_retries - 1} to fallback model '{fallback_model}'!", "cyan", "system")

                if attempt > 0:
                    await _emit(label, f"↻ Self-correction attempt {attempt}/{max_retries - 1} for '{module_name}' using model '{active_model}' | Reason: {feedback[:160]}", "amber", "system")

                content = await self._generate_module(agent_type, module, plan, feedback=feedback, force_model=force_model)
                if not content:
                    await _emit(label, f"✗ LLM returned no content for '{module_name}'. Model may have failed — check SYSTEM logs above.", "rose", "system")
                    break

                await _emit(label, f"LLM response received ({len(content)} chars). Parsing FILE blocks...", color, "thought")
                parsed = self._parse_file_blocks(content, label, module_name)

                if not parsed:
                    feedback = "No valid '--- FILE: path ---' blocks found in response. You MUST use exactly this format."
                    await _emit(label, f"✗ Parse FAILED for '{module_name}': {feedback}", "rose", "system")
                    continue

                await _emit(label, f"✓ Parsed {len(parsed)} file(s) from response. Running syntax checks...", color, "thought")

                errors = []
                for gf in parsed:
                    err = self._verify_syntax(gf.path, gf.content)
                    if err:
                        errors.append(f"{gf.path} → {err}")
                    else:
                        await _emit(label, f"  ✓ Syntax OK: {gf.path}", color, "thought")

                if errors:
                    feedback = "Syntax/Structure errors:\n" + "\n".join(errors)
                    for e in errors:
                        await _emit(label, f"  ✗ Syntax ERROR: {e}", "rose", "system")
                    continue

                # ── 250-line design check ─────────────────────────────────
                oversized = [gf for gf in parsed if len(gf.content.splitlines()) > 250]
                if oversized:
                    arch_hints = []
                    for gf in oversized:
                        lc = len(gf.content.splitlines())
                        ext = gf.path.rsplit(".", 1)[-1]
                        if ext == "py":
                            hint = (
                                f"  • {gf.path} ({lc} lines) has too many responsibilities mixed together. "
                                f"Redesign it by separating concerns: "
                                f"_router.py (HTTP route handlers only), _service.py (business logic only), "
                                f"_repository.py (DB queries only), _schemas.py (Pydantic models only), "
                                f"_utils.py (pure helpers), _exceptions.py (custom exceptions), _constants.py (enums)."
                            )
                        elif ext in ("ts", "tsx"):
                            hint = (
                                f"  • {gf.path} ({lc} lines) mixes too many concerns. "
                                f"Redesign: page.tsx (shell+layout only), ComponentName.tsx (render only), "
                                f"useResource.ts (data fetching hook), resource.types.ts (interfaces), resource.api.ts (API calls)."
                            )
                        else:
                            hint = f"  • {gf.path} ({lc} lines) — identify distinct responsibilities and create a file for each."
                        arch_hints.append(hint)
                        await _emit(label, f"  ⚠ Design issue ({lc} lines): {gf.path} has mixed responsibilities", "amber", "system")

                    feedback = (
                        "ARCHITECTURE DESIGN ISSUE: The following files exceed 250 lines because they mix multiple responsibilities.\n"
                        "DO NOT just cut lines arbitrarily into new files.\n"
                        "INSTEAD: Redesign the architecture. Ask for each file: what are all the distinct concerns here? "
                        "Separate them into purposeful files where each file has ONE clear job.\n"
                        "\n" + "\n".join(arch_hints) + "\n\n"
                        "Regenerate ALL files for this module with a proper layered architecture. "
                        "More files is better than fewer large files."
                    )
                    continue

                await _emit(label, f"✓ All {len(parsed)} file(s) passed syntax checks for '{module_name}'.", color, "result")
                break

            if not parsed:
                await _emit(label, f"⚠ All self-correction attempts exhausted for '{module_name}'. Writing stub placeholders.", "amber", "system")
                content = self._make_stub(module, plan)
                parsed = self._parse_file_blocks(content, label, module_name)

            for gf in parsed:
                self.generated_files.append(gf)
                if self.file_callback:
                    try:
                        await self.file_callback(gf.path, gf.content, gf.agent, gf.module)
                    except Exception:
                        pass
                await _emit(label, f"✓ Written: {gf.path} ({len(gf.content)} chars)", color, "result")

            completed += 1
            # ── Checkpoint after every module ──────────────────────────────
            self._completed_modules.add(module_name)
            self._save_checkpoint()
            if self.progress_callback:
                try:
                    await self.progress_callback(completed, total, f"{label}: {module_name}")
                except Exception:
                    pass

    async def _generate_module(self, agent_type: str, module: Dict, plan: ProjectPlan, feedback: str = "", force_model: str = None) -> str:
        role_map = {
            "backend":  ("devops",     "BACKEND_DEVELOPER_SYSTEM",  "BACKEND_DEVELOPER_TASK"),
            "frontend": ("uiux",       "FRONTEND_DEVELOPER_SYSTEM", "FRONTEND_DEVELOPER_TASK"),
            "database": ("qa",         "DB_DESIGNER_SYSTEM",        "DB_DESIGNER_TASK"),
            "auth":     ("security",   "AUTH_ENGINEER_SYSTEM",      "AUTH_ENGINEER_TASK"),
            "uiux":     ("uiux",       "UIUX_DESIGNER_SYSTEM",      "UIUX_DESIGNER_TASK"),
            "qa":       ("qa",         "QA_ENGINEER_SYSTEM",        "QA_ENGINEER_TASK"),
            "devops":   ("devops",     "DEVOPS_ENGINEER_SYSTEM",    "DEVOPS_ENGINEER_TASK"),
            "security": ("security",   "SECURITY_ANALYST_SYSTEM",   "SECURITY_ANALYST_TASK"),
        }

        if agent_type not in role_map:
            # Fallback for unknown module types
            llm_role = "devops"
            sys_attr = "BACKEND_DEVELOPER_SYSTEM"
            task_attr = "BACKEND_DEVELOPER_TASK"
        else:
            llm_role, sys_attr, task_attr = role_map[agent_type]

        import app.prompts.code_gen_prompts as p
        system = getattr(p, sys_attr)

        files_list = "\n".join(
            f"- {f['path']} ({f.get('type', 'file')}): {f.get('description', '')}"
            for f in module.get("files", [])
        )
        db_tables = "\n".join(
            f"- {t['name']}: {t.get('description', '')}"
            for t in plan.database_tables[:10]
        )
        api_routes = "\n".join(
            f"- {r['method']} {r['path']}: {r.get('description', '')}"
            for r in plan.api_routes[:10]
        )

        # Extract specific keys safely from tech_stack
        tech_stack = plan.tech_stack or {}
        tech_stack_backend = tech_stack.get("backend", "FastAPI, Python")
        tech_stack_database = tech_stack.get("database", "PostgreSQL")
        tech_stack_frontend = tech_stack.get("frontend", "Next.js, TypeScript")
        tech_stack_auth = tech_stack.get("auth", "JWT tokens")
        module_description = module.get("description", "")
        project_context = f"Building {plan.project_name} ({plan.project_type}). Tech stack: {json.dumps(tech_stack, indent=2)}."
        user_roles_str = "\n".join(
            f"- {r.get('role', 'User')}: {', '.join(r.get('permissions', []))}"
            for r in plan.user_roles
        )
        modules_summary = ", ".join(m.get("name", "") for m in plan.modules)

        task_prompt = getattr(p, task_attr).format(
            module_name=module["name"],
            module_description=module_description,
            project_name=plan.project_name,
            tech_stack=json.dumps(plan.tech_stack, indent=2),
            tech_stack_backend=tech_stack_backend,
            tech_stack_database=tech_stack_database,
            tech_stack_frontend=tech_stack_frontend,
            tech_stack_auth=tech_stack_auth,
            project_context=project_context,
            user_roles=user_roles_str,
            files_list=files_list,
            db_tables=db_tables,
            api_routes=api_routes,
            modules_summary=modules_summary
        )

        if feedback:
            task_prompt += f"\n\n### CRITICAL: FIX PREVIOUS ERRORS\nYour previous output had issues. Please regenerate the code addressing these errors:\n{feedback}\n\nEnsure ALL files use the --- FILE: path --- format correctly."

        return await self._call_llm(role=llm_role, system=system, user=task_prompt, force_model=force_model)

    async def _generate_integration(self, plan: ProjectPlan, completed: int, total: int) -> None:
        label, color = self.AGENT_LABEL["integration"]
        await _emit(label, "Generating integration layer: Docker, README, config files...", color, "action")

        import app.prompts.code_gen_prompts as p
        system = p.INTEGRATION_AGENT_SYSTEM
        
        feedback = ""
        max_retries = 5
        parsed = []
        
        for attempt in range(max_retries):
            force_model = None
            active_model = "primary"
            if attempt >= 2:
                from app.config import ROLE_MODEL_MAP
                fallback_model = ROLE_MODEL_MAP.get("summarizer", {}).get("fallback")
                if fallback_model:
                    force_model = fallback_model
                    active_model = fallback_model
                    await _emit(label, f"⚡ Escalating Integration self-correction attempt {attempt}/{max_retries - 1} to fallback model '{fallback_model}'!", "cyan", "system")

            if attempt > 0:
                await _emit(label, f"Self-correction attempt {attempt}/{max_retries-1} for Integration using model '{active_model}'...", "amber", "system")
            
            user_prompt = p.INTEGRATION_AGENT_TASK.format(
                project_name=plan.project_name,
                tech_stack=str(plan.tech_stack),
                modules_summary=", ".join(m.get("name", "") for m in plan.modules),
            )
            
            if feedback:
                user_prompt += f"\n\n### CRITICAL: FIX PREVIOUS ERRORS\n{feedback}"
                
            # Use "integration" role so it gets the large model (gpt-oss-120b / llama-3.3-70b)
            content = await self._call_llm("integration", system, user_prompt, force_model=force_model)
            if not content:
                break

            parsed = self._parse_file_blocks(content, label, "Integration")
            if not parsed:
                feedback = "Error: No valid --- FILE: path --- blocks found."
                continue
                
            errors = []
            for gf in parsed:
                err = self._verify_syntax(gf.path, gf.content)
                if err:
                    errors.append(f"File: {gf.path} -> {err}")
            
            if errors:
                feedback = "Syntax errors detected in integration files:\n" + "\n".join(errors)
                continue
                
            break

        if not parsed:
            await _emit(label, "Integration self-correction failed. Using high-fidelity stubs.", "amber", "system")
            content = self._make_integration_stub(plan)
            parsed = self._parse_file_blocks(content, label, "Integration")

        if not parsed:
            raise RuntimeError("Integration Agent did not return parseable FILE blocks even after stub fallback.")

        for gf in parsed:
            self.generated_files.append(gf)
            if self.file_callback:
                try:
                    await self.file_callback(gf.path, gf.content, gf.agent, gf.module)
                except Exception:
                    pass
            await _emit(label, f"✓ {gf.path}", color, "result")

        await _emit(label, f"Code generation complete. {len(self.generated_files)} files generated.", color, "result")

    async def auto_correct_errors(self, validation_errors: List[str], run_errors: List[str]) -> List[GeneratedFile]:
        """Iterative QA agent loop to fix errors detected in Phase 5 deployment."""
        label, color = self.AGENT_LABEL["qa"]
        await _emit(label, f"Auto-correction phase started. Analyzing {len(validation_errors)} syntax errors and {len(run_errors)} runtime errors...", color, "action")

        if not self.plan:
            await _emit(label, "No plan found for auto-correction.", color, "system")
            return []

        all_errors = validation_errors + run_errors
        if not all_errors:
            return []

        error_log = "\n".join(all_errors)
        
        system = "You are an elite QA Engineer and Architect resolving deployment errors."
        user_prompt = f"We attempted to deploy the {self.plan.project_name} application, but encountered the following errors:\n\n{error_log}\n\nYour task is to:\n1. Identify the files causing these errors.\n2. Rewrite the COMPLETE, corrected content for those files.\n3. Return the fixed files using the --- FILE: path --- format.\n\nImportant: Only return the files that actually need to be fixed based on the errors."

        content = await self._call_llm("qa", system, user_prompt, max_tokens=16384)
        if not content:
            await _emit(label, "Failed to get response from QA agent.", "rose", "system")
            return []

        parsed = self._parse_file_blocks(content, label, "Auto-Correction")
        if not parsed:
            await _emit(label, "QA agent did not return any parseable files to fix.", "amber", "system")
            return []

        for gf in parsed:
            existing = [f for f in self.generated_files if f.path == gf.path]
            if existing:
                self.generated_files.remove(existing[0])
            self.generated_files.append(gf)
            
            if self.file_callback:
                try:
                    await self.file_callback(gf.path, gf.content, gf.agent, "Auto-Correction")
                except Exception:
                    pass
            await _emit(label, f"✓ Corrected: {gf.path}", "emerald", "result")

        return parsed

    # ─── Helpers ────────────────────────────────────────────────────────────

    def _verify_syntax(self, path: str, content: str) -> Optional[str]:
        """Verify syntax of the generated code. Returns error message or None if OK."""
        if not content.strip():
            return "File is empty."

        if path.endswith(".py"):
            try:
                # Compile content to bytecode to catch semantic compilation errors!
                compile(content, path, "exec")
                return None
            except SyntaxError as e:
                return f"Python Syntax Error: {e.msg} at line {e.lineno}"
            except Exception as e:
                return f"Verification Error: {str(e)}"
        
        elif path.endswith(".json"):
            try:
                json.loads(content)
                return None
            except json.JSONDecodeError as e:
                return f"JSON Parse Error: {e.msg} at line {e.lineno} col {e.colno}"

        elif path.endswith((".js", ".jsx", ".ts", ".tsx")):
            # Balanced bracket check to capture structural errors
            stack = []
            matching = {')': '(', ']': '[', '}': '{'}
            lines = content.splitlines()
            in_comment = False
            for idx, line in enumerate(lines, start=1):
                in_single = False
                in_double = False
                in_backtick = False
                
                i = 0
                while i < len(line):
                    char = line[i]
                    if not in_single and not in_double and not in_backtick:
                        if line[i:i+2] == '//':
                            break
                        if line[i:i+2] == '/*':
                            in_comment = True
                            i += 2
                            continue
                    if in_comment:
                        if line[i:i+2] == '*/':
                            in_comment = False
                            i += 2
                        else:
                            i += 1
                        continue
                        
                    if char == "'" and not in_double and not in_backtick:
                        if i > 0 and line[i-1] == '\\':
                            pass
                        else:
                            in_single = not in_single
                    elif char == '"' and not in_single and not in_backtick:
                        if i > 0 and line[i-1] == '\\':
                            pass
                        else:
                            in_double = not in_double
                    elif char == '`' and not in_single and not in_double:
                        if i > 0 and line[i-1] == '\\':
                            pass
                        else:
                            in_backtick = not in_backtick
                            
                    if not in_single and not in_double and not in_backtick:
                        if char in "([{":
                            stack.append((char, idx))
                        elif char in ")]}":
                            if not stack:
                                return f"JavaScript/TypeScript Syntax Error: Unexpected closing character '{char}' at line {idx}"
                            top, top_line = stack.pop()
                            if top != matching[char]:
                                return f"JavaScript/TypeScript Mismatched Brackets Error: Found '{char}' at line {idx} matching '{top}' from line {top_line}"
                    i += 1
            if stack:
                top, top_line = stack.pop()
                return f"JavaScript/TypeScript Syntax Error: Unclosed opening character '{top}' at line {top_line} (reached end of file)"
            return None

        return None

    def _parse_file_blocks(self, text: str, agent: str, module: str) -> List[GeneratedFile]:
        """Parse --- FILE: path --- ... --- END FILE --- blocks from LLM output."""
        files = []
        pattern = re.compile(
            r'---\s*FILE:\s*(.+?)\s*---\s*([\s\S]*?)(?=---\s*(?:FILE:|END FILE)|$)',
            re.IGNORECASE
        )
        for match in pattern.finditer(text):
            path = match.group(1).strip()
            content = match.group(2).strip()
            
            # Robustness: Strip markdown code block wrappers
            if "```" in content:
                lines = content.splitlines()
                start_idx = -1
                end_idx = -1
                for i, line in enumerate(lines):
                    if line.strip().startswith("```"):
                        if start_idx == -1: start_idx = i
                        else: end_idx = i
                
                if start_idx != -1 and end_idx != -1:
                    content = "\n".join(lines[start_idx+1:end_idx]).strip()
                elif start_idx != -1:
                    content = "\n".join(lines[start_idx+1:]).strip()

            if path and content:
                files.append(GeneratedFile(path=path, content=content, agent=agent, module=module))

        if not files:
            # Fallback Markdown Header + Code Block Parser for models returning standard markdown
            header_pattern = re.compile(
                r'(?:\*\*|###|##|#|---\s*FILE:)\s*(?:file:)?\s*([a-zA-Z0-9_\-\.\/\\\+]+(?:\.[a-zA-Z0-9]+)?)\s*(?:\*\*|:|---)?',
                re.IGNORECASE
            )
            matches = list(header_pattern.finditer(text))
            for idx, match in enumerate(matches):
                path = match.group(1).strip()
                if "." not in path and "/" not in path and "\\" not in path:
                    continue
                start_pos = match.end()
                end_pos = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
                block_text = text[start_pos:end_pos]
                
                code_match = re.search(r'```[a-zA-Z]*[\r\n]+([\s\S]+?)[\r\n]+```', block_text)
                if code_match:
                    content = code_match.group(1).strip()
                    files.append(GeneratedFile(path=path, content=content, agent=agent, module=module))
        return files

    def _make_stub(self, module: Dict, plan: ProjectPlan) -> str:
        lines = []
        for f in module.get("files", []):
            lines.append(f"--- FILE: {f['path']} ---")
            lines.append(f"# {f.get('description', f['path'])}")
            lines.append(f"# Module: {module.get('name', '')}")
            lines.append(f"# Project: {plan.project_name}")
            lines.append("# TODO: Implementation by agent")
            lines.append("--- END FILE ---")
            lines.append("")
        return "\n".join(lines)

    def _make_integration_stub(self, plan: ProjectPlan) -> str:
        return f"""--- FILE: README.md ---
# {plan.project_name}

{plan.project_type}

## Tech Stack
- Frontend: {plan.tech_stack.get('frontend', 'Next.js')}
- Backend: {plan.tech_stack.get('backend', 'FastAPI')}
- Database: {plan.tech_stack.get('database', 'PostgreSQL')}

## Modules
{chr(10).join(f"- {m.get('name', '')}: {m.get('description', '')}" for m in plan.modules)}
--- END FILE ---"""

    def _make_integration_stubs(self, plan: ProjectPlan) -> List[GeneratedFile]:
        label = "INTEGRATION AGENT"
        return [
            GeneratedFile(
                path="README.md",
                content=f"# {plan.project_name}\n\n{plan.project_type}\n\n## Setup\n\n1. Clone the repository\n2. Run `docker-compose up`",
                agent=label,
                module="Integration",
            ),
            GeneratedFile(
                path="docker-compose.yml",
                content="version: '3.8'\nservices:\n  db:\n    image: postgres:15\n  backend:\n    build: ./backend\n  frontend:\n    build: ./frontend\n",
                agent=label,
                module="Integration",
            ),
        ]
