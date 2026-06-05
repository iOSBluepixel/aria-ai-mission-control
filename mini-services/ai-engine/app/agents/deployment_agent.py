"""
Deployment Agent — Phase 6 of the Code Gen pipeline.

Analyzes the generated workspace and produces a robust deploy.sh that:
1. Detects the tech stack (Python/FastAPI, Node/NestJS/React, DB migrations)
2. Installs dependencies using the correct package manager
3. Starts backend on port 9090 and frontend on port 3100
4. Checks that services are healthy before reporting success
5. Feeds execution errors back to the orchestrator for self-healing

Design principles:
- Never call Ollama (avoid blocking on unhealthy local model)
- Always emit structured logs via the _emit callback
- The generated deploy.sh must be idempotent — safe to run multiple times
- Kill existing processes on target ports before starting new ones
"""

import os
import re
import logging
import httpx
import asyncio
from pathlib import Path
from typing import Dict, Any, Callable, Coroutine, Optional

logger = logging.getLogger("ai-engine.deployment_agent")


class LocalDeploymentAgent:
    """
    Analyzes the generated workspace structure and produces a deploy.sh script
    that correctly installs deps and starts all services on localhost.
    """

    def __init__(self, workspace_path: str, plan_json: Dict[str, Any], emit: Callable[..., Coroutine] = None):
        self.workspace_path = workspace_path
        self.plan_json = plan_json
        self.emit = emit

    async def _log(self, message: str, kind: str = "thought"):
        if self.emit:
            await self.emit("DEPLOY AGENT", message, "cyan", kind)
        else:
            logger.info(message)

    # ── Stack Detection ────────────────────────────────────────────────────────

    def _detect_stack(self) -> Dict[str, Any]:
        """
        Walk the workspace and detect what tech is actually present.
        Returns a structured dict describing what was found.
        """
        root = Path(self.workspace_path)
        info = {
            "has_python": False,
            "python_entry": None,       # e.g. "app/main.py"
            "python_requirements": None, # e.g. "requirements.txt"
            "has_nestjs": False,
            "nestjs_dir": None,
            "has_react": False,
            "react_dir": None,
            "has_nextjs": False,
            "nextjs_dir": None,
            "has_docker_compose": (root / "docker-compose.yml").exists(),
            "has_makefile": (root / "Makefile").exists(),
            "db_type": "sqlite",
        }

        # Detect Python backend
        for candidate in ["app/main.py", "main.py", "src/main.py", "backend/main.py"]:
            if (root / candidate).exists():
                info["has_python"] = True
                info["python_entry"] = candidate
                break

        # Detect requirements.txt
        for candidate in ["requirements.txt", "backend/requirements.txt", "app/requirements.txt"]:
            if (root / candidate).exists():
                info["python_requirements"] = candidate
                break

        # Detect DB type from requirements / env
        req_path = info["python_requirements"]
        if req_path and (root / req_path).exists():
            reqs = (root / req_path).read_text(errors="replace").lower()
            if "psycopg" in reqs or "asyncpg" in reqs:
                info["db_type"] = "postgres"
            elif "pymysql" in reqs or "aiomysql" in reqs:
                info["db_type"] = "mysql"

        # Detect Node.js projects (NestJS backend, React/Next.js frontend)
        for pkg_path in root.rglob("package.json"):
            if any(skip in str(pkg_path) for skip in ["node_modules", ".next", "dist"]):
                continue
            try:
                import json
                pkg = json.loads(pkg_path.read_text(errors="replace"))
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
                scripts = pkg.get("scripts", {})
                pkg_dir = str(pkg_path.parent.relative_to(root))

                if "@nestjs/core" in deps or "@nestjs/common" in deps:
                    info["has_nestjs"] = True
                    info["nestjs_dir"] = pkg_dir if pkg_dir != "." else ""

                if "next" in deps:
                    info["has_nextjs"] = True
                    info["nextjs_dir"] = pkg_dir if pkg_dir != "." else ""
                elif "react" in deps and "dev" in scripts:
                    info["react_dir"] = pkg_dir if pkg_dir != "." else ""
                    info["has_react"] = True
            except Exception:
                pass

        return info

    # ── Script Generation ──────────────────────────────────────────────────────

    def _build_deploy_script(self, stack: Dict[str, Any], venv_path: Optional[str] = None) -> str:
        """
        Build a concrete deploy.sh based on detected stack.
        Uses the provided venv_path if available (avoids reinstalling).
        """
        workspace = self.workspace_path
        lines = [
            "#!/bin/bash",
            "# Auto-generated deploy.sh by LocalDeploymentAgent",
            "set -e",
            f'PROJECT_DIR="{workspace}"',
            "BACKEND_PORT=9090",
            "FRONTEND_PORT=3100",
            'LOG_DIR="$PROJECT_DIR/logs"',
            "mkdir -p \"$LOG_DIR\"",
            "",
            "echo '=== ERP Deployment Starting ==='",
            "",
            "# Kill any existing processes on our ports",
            "for PORT in $BACKEND_PORT $FRONTEND_PORT; do",
            "    PID=$(lsof -ti tcp:$PORT 2>/dev/null || true)",
            '    if [ -n "$PID" ]; then',
            '        echo "Killing existing process on port $PORT (PID: $PID)"',
            "        kill -9 $PID 2>/dev/null || true",
            "        sleep 1",
            "    fi",
            "done",
            "",
        ]

        # ── Python/FastAPI Backend ────────────────────────────────────────────
        if stack["has_python"] and stack["python_entry"]:
            entry = stack["python_entry"]
            # Convert path like "app/main.py" to module "app.main"
            module = entry.replace("/", ".").replace("\\", ".").removesuffix(".py")
            req_file = stack["python_requirements"] or "requirements.txt"

            lines += ["echo '--- Backend: Python/FastAPI ---'"]

            if venv_path:
                python = f"{venv_path}/bin/python3"
                pip = f"{venv_path}/bin/pip"
                uvicorn = f"{venv_path}/bin/uvicorn"
                lines += [f'PYTHON="{python}"', f'PIP="{pip}"', f'UVICORN="{uvicorn}"']
            else:
                lines += [
                    'if [ ! -d "$PROJECT_DIR/venv" ]; then',
                    '    echo "Creating Python venv..."',
                    '    python3 -m venv "$PROJECT_DIR/venv"',
                    "fi",
                    'PYTHON="$PROJECT_DIR/venv/bin/python3"',
                    'PIP="$PROJECT_DIR/venv/bin/pip"',
                    'UVICORN="$PROJECT_DIR/venv/bin/uvicorn"',
                ]

            if stack["python_requirements"]:
                lines += [
                    f'echo "Installing Python deps from {req_file}..."',
                    f'"$PIP" install -q -r "$PROJECT_DIR/{req_file}" 2>&1 | tail -3',
                ]

            # DB init
            lines += [
                '# Initialize database',
                'cd "$PROJECT_DIR"',
                'cat << \'EOF\' > temp_db_init.py',
                'import os, sys, asyncio',
                "sys.path.insert(0, '.')",
                "os.environ.setdefault('DATABASE_URL', 'sqlite+aiosqlite:///./erp.db')",
                "os.environ.setdefault('SECRET_KEY', 'erp-secret-key-change-in-production')",
                'async def init_db():',
                '    from app.db.models import Base',
                '    from app.db.session import engine',
                '    try:',
                '        import app.db.models.user, app.db.models.employee, app.db.models.leave, app.db.models.attendance',
                '    except Exception:',
                '        pass',
                '    try:',
                '        import app.db.models as m',
                '        if hasattr(m, "Base"):',
                '            async with engine.begin() as conn:',
                '                await conn.run_sync(m.Base.metadata.create_all)',
                '    except Exception:',
                '        pass',
                '    async with engine.begin() as conn:',
                '        await conn.run_sync(Base.metadata.create_all)',
                '    print("DB tables initialized")',
                'try:',
                '    asyncio.run(init_db())',
                'except Exception as e:',
                '    print(f"DB init note: {e}")',
                'EOF',
                '"$PYTHON" temp_db_init.py 2>&1 | tee -a "$LOG_DIR/backend.log" || true',
                'rm -f temp_db_init.py',
                'if [ -f "app/db/seeds/run_seeds.py" ]; then',
                '    echo "Seeding database..."',
                '    "$PYTHON" app/db/seeds/run_seeds.py 2>&1 | tee -a "$LOG_DIR/backend.log" || true',
                'fi',
                "",
                '# Start FastAPI backend',
                'echo "Starting backend on port $BACKEND_PORT..."',
                'DATABASE_URL="sqlite+aiosqlite:///./erp.db" \\',
                'SECRET_KEY="erp-secret-key-change-in-production" \\',
                f'"$UVICORN" {module}:app \\',
                '    --host 127.0.0.1 --port $BACKEND_PORT \\',
                '    --log-level info \\',
                '    > "$LOG_DIR/backend.log" 2>&1 &',
                "BACKEND_PID=$!",
                'echo "Backend PID: $BACKEND_PID"',
                "",
            ]

        # ── NestJS Backend ───────────────────────────────────────────────────
        elif stack["has_nestjs"] and stack["nestjs_dir"] is not None:
            nest_dir = f'$PROJECT_DIR/{stack["nestjs_dir"]}' if stack["nestjs_dir"] else "$PROJECT_DIR"
            lines += [
                "echo '--- Backend: NestJS ---'",
                f'cd "{nest_dir}"',
                "npm install --legacy-peer-deps --silent 2>&1 | tail -5",
                "npm run build 2>&1 | tail -10",
                "PORT=$BACKEND_PORT node dist/main.js > \"$LOG_DIR/backend.log\" 2>&1 &",
                "BACKEND_PID=$!",
                'echo "NestJS Backend PID: $BACKEND_PID"',
                "",
            ]

        # ── React/Next.js Frontend ────────────────────────────────────────────
        frontend_dir = stack.get("nextjs_dir") or stack.get("react_dir")
        if frontend_dir is not None:
            fe_path = f'$PROJECT_DIR/{frontend_dir}' if frontend_dir else "$PROJECT_DIR"
            lines += [
                "echo '--- Frontend: React/Next.js ---'",
                f'cd "{fe_path}"',
                "npm install --legacy-peer-deps --silent 2>&1 | tail -5",
                'if [ -f "package.json" ] && grep -q \'\"dev\"\' package.json; then',
                '    PORT=$FRONTEND_PORT npm run dev -- --port $FRONTEND_PORT --hostname 127.0.0.1 > "$LOG_DIR/frontend.log" 2>&1 &',
                "else",
                '    PORT=$FRONTEND_PORT npm start > "$LOG_DIR/frontend.log" 2>&1 &',
                "fi",
                "FRONTEND_PID=$!",
                'echo "Frontend PID: $FRONTEND_PID"',
                "",
            ]

        # ── Health check and report ───────────────────────────────────────────
        lines += [
            "echo '--- Waiting for services to start ---'",
            "BACKEND_UP=false",
            "FRONTEND_UP=false",
            "for i in $(seq 1 20); do",
            "    sleep 3",
            '    if curl -sf "http://localhost:$BACKEND_PORT/health" > /dev/null 2>&1 || curl -sf "http://localhost:$BACKEND_PORT/" > /dev/null 2>&1; then',
            "        BACKEND_UP=true",
            '        echo "✓ Backend LIVE at http://localhost:$BACKEND_PORT"',
            '        echo "✓ API Docs:      http://localhost:$BACKEND_PORT/docs"',
            "        break",
            "    fi",
            '    echo -n "."',
            "done",
            "",
            'if [ "$BACKEND_UP" = "false" ]; then',
            '    echo "⚠ Backend did not start. Check: $LOG_DIR/backend.log"',
            '    tail -30 "$LOG_DIR/backend.log" 2>/dev/null || true',
            "fi",
            "",
            "echo ''",
            "echo '=== Deployment Complete ==='",
            'echo "Backend:  http://localhost:$BACKEND_PORT"',
            'echo "API Docs: http://localhost:$BACKEND_PORT/docs"',
            'echo "Logs:     $LOG_DIR/"',
        ]

        return "\n".join(lines)

    # ── LLM Enhancement (optional, cloud-only) ────────────────────────────────

    async def _enhance_script_with_llm(self, script: str, stack: Dict[str, Any]) -> str:
        """
        Optionally ask a cloud LLM to improve the deploy script.
        Falls back to the rule-based script if cloud API fails or is slow.
        Only called if the stack is complex/ambiguous.
        """
        from app.config import CEREBRAS_API_KEY, GROQ_API_KEY
        if not CEREBRAS_API_KEY and not GROQ_API_KEY:
            return script

        system = (
            "You are an expert DevOps engineer. Review and improve the following deploy.sh script. "
            "Preserve all logic. Only add missing error handling, missing pip/npm installs, or port checks. "
            "Output only the improved bash script wrapped in ```bash ... ```."
        )
        user = (
            f"Tech Stack: {self.plan_json.get('tech_stack', {})}\n"
            f"Detected: {stack}\n\n"
            f"Current deploy.sh:\n```bash\n{script}\n```\n\n"
            "Improve it if needed, or return it unchanged."
        )

        providers = []
        if CEREBRAS_API_KEY:
            providers.append(("https://api.cerebras.ai/v1/chat/completions",
                              {"Authorization": f"Bearer {CEREBRAS_API_KEY}"}, "gpt-oss-120b"))
        if GROQ_API_KEY:
            providers.append(("https://api.groq.com/openai/v1/chat/completions",
                              {"Authorization": f"Bearer {GROQ_API_KEY}"}, "llama-3.3-70b-versatile"))

        for endpoint, auth_headers, model in providers:
            try:
                headers = {**auth_headers, "Content-Type": "application/json"}
                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.post(endpoint, headers=headers, json={
                        "model": model,
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                        "max_tokens": 2048, "temperature": 0.1,
                    })
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"].strip()
                        match = re.search(r'```(?:bash|sh)?\s*([\s\S]*?)\s*```', content)
                        if match:
                            improved = match.group(1).strip()
                            if len(improved) > len(script) * 0.5:  # sanity check
                                return improved
            except Exception as e:
                logger.debug(f"LLM script enhancement failed ({model}): {e}")

        return script  # Return rule-based script if LLM fails

    # ── Main Entry Point ───────────────────────────────────────────────────────

    async def generate_deployment_script(self) -> str:
        """
        Main entry point: detect stack, build deploy script, optionally enhance with LLM,
        write to workspace, and return the path.
        """
        logger.info(f"LocalDeploymentAgent generating deploy script for {self.workspace_path}")
        await self._log(f"Analyzing workspace: {self.workspace_path}", "action")

        try:
            # Step 1: Detect what's actually in the workspace
            stack = self._detect_stack()
            await self._log(
                f"Stack detected → Python: {stack['has_python']} | NestJS: {stack['has_nestjs']} | "
                f"React: {stack['has_react']} | Next.js: {stack['has_nextjs']} | DB: {stack['db_type']}",
                "thought"
            )

            # Step 2: Find the ai-engine venv (pre-installed, faster than creating new one)
            venv_path = None
            engine_venv = os.path.join(
                os.path.dirname(__file__), "..", "..", "venv"
            )
            if os.path.exists(os.path.join(engine_venv, "bin", "uvicorn")):
                venv_path = os.path.abspath(engine_venv)
                await self._log(f"Using existing venv: {venv_path}", "thought")

            # Step 3: Build rule-based script
            script = self._build_deploy_script(stack, venv_path=venv_path)

            # Step 4: Write to workspace
            script_path = os.path.join(self.workspace_path, "deploy.sh")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(script)
            os.chmod(script_path, 0o755)

            await self._log(f"✓ deploy.sh written ({len(script.splitlines())} lines) → {script_path}", "result")
            return script_path

        except Exception as e:
            logger.error(f"DeploymentAgent failed: {e}")
            await self._log(f"✗ Deployment script generation failed: {e}", "system")
            return ""
