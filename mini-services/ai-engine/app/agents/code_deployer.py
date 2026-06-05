"""
Code Deployer — Phase 5 of the Code Gen pipeline.

Responsibilities:
  1. Write all generated files to disk at storage/generated/<mission_id>/
  2. Run Python syntax validation (compile) on every .py file
  3. Detect the project type (FastAPI, Next.js, or both)
  4. Install dependencies and start both backend and frontend on free ports
  5. Broadcast live telemetry via the same _emit channel
  6. Return (output_dir, backend_url, frontend_url, validation_report)
"""

from __future__ import annotations

import asyncio
import logging
import os
import py_compile
import socket
import time
from pathlib import Path
from typing import Any, Callable, Coroutine, Dict, List, Optional, Tuple

logger = logging.getLogger("ai-engine.code_deployer")

# Registry of running deployed processes (lists of Process objects) keyed by mission_id
# so they can be killed when a new build is requested.
_running_processes: Dict[str, List[asyncio.subprocess.Process]] = {}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _find_free_port(start: int = 9090) -> int:
    """Return the first free TCP port >= start."""
    for port in range(start, start + 200):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return start  # fallback (unlikely to hit)


async def _wait_for_port(port: int, timeout: float = 20.0) -> bool:
    """Poll localhost:<port> until it accepts connections or timeout."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection("127.0.0.1", port), timeout=1.0
            )
            writer.close()
            await writer.wait_closed()
            return True
        except Exception:
            await asyncio.sleep(0.5)
    return False


def _validate_python_files(root: Path) -> Tuple[int, int, List[str]]:
    """
    Run compile() on every .py file under root to ensure it passes all syntax checks.
    Returns (ok_count, err_count, list_of_error_strings).
    """
    ok, errors = 0, []
    for py_file in root.rglob("*.py"):
        try:
            # Open and run compilation check
            content = py_file.read_text(encoding="utf-8", errors="replace")
            compile(content, str(py_file), "exec")
            ok += 1
        except SyntaxError as e:
            errors.append(f"{py_file.relative_to(root)}: line {e.lineno}: {e.msg}")
        except Exception as e:
            errors.append(f"{py_file.relative_to(root)}: {str(e)}")
    return ok, len(errors), errors


def _detect_project_type(root: Path) -> Dict[str, Any]:
    """
    Inspect the generated file tree and return a dict describing what was built.
    """
    info: Dict[str, Any] = {
        "has_fastapi": False,
        "fastapi_entry": None,
        "has_nextjs": False,
        "nextjs_dir": None,
        "has_requirements": False,
        "requirements_path": None,
        "py_files": 0,
        "ts_files": 0,
    }

    for p in root.rglob("*.py"):
        info["py_files"] += 1
        content = p.read_text(errors="replace")
        if "FastAPI" in content or "from fastapi" in content.lower():
            info["has_fastapi"] = True
            # Prefer main.py or app.py as the entry point
            if p.name in ("main.py", "app.py") and info["fastapi_entry"] is None:
                info["fastapi_entry"] = p

    for p in root.rglob("*.ts"):
        info["ts_files"] += 1
    for p in root.rglob("*.tsx"):
        info["ts_files"] += 1

    # Requirements
    for candidate in ["requirements.txt", "backend/requirements.txt"]:
        req = root / candidate
        if req.exists():
            info["has_requirements"] = True
            info["requirements_path"] = req
            break

    # Next.js
    for candidate in ["package.json", "frontend/package.json"]:
        pkg = root / candidate
        if pkg.exists():
            content = pkg.read_text(errors="replace")
            if "next" in content:
                info["has_nextjs"] = True
                info["nextjs_dir"] = pkg.parent
                break

    # Auto-bootstrap Next.js config if we have TSX files but no package.json (Self-Healing)
    if not info["has_nextjs"] and info["ts_files"] > 0:
        target_dir = root / "frontend" if (root / "frontend").is_dir() else root
        pkg_json = target_dir / "package.json"
        ts_config = target_dir / "tsconfig.json"
        
        import json
        default_pkg = {
            "name": "nextjs-frontend",
            "version": "1.0.0",
            "private": True,
            "scripts": {
                "dev": "next dev",
                "build": "next build",
                "start": "next start"
            },
            "dependencies": {
                "react": "^18.2.0",
                "react-dom": "^18.2.0",
                "next": "^14.1.0",
                "lucide-react": "^0.300.0",
                "framer-motion": "^10.16.4"
            }
        }
        
        default_tsconfig = {
            "compilerOptions": {
                "target": "es5",
                "lib": ["dom", "dom.iterable", "esnext"],
                "allowJs": True,
                "skipLibCheck": True,
                "strict": False,
                "forceConsistentCasingInFileNames": True,
                "noEmit": True,
                "esModuleInterop": True,
                "module": "esnext",
                "moduleResolution": "node",
                "resolveJsonModule": True,
                "isolatedModules": True,
                "jsx": "preserve",
                "incremental": True,
                "paths": {
                    "@/*": ["./*"]
                }
            },
            "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx"],
            "exclude": ["node_modules"]
        }
        
        try:
            pkg_json.write_text(json.dumps(default_pkg, indent=2), encoding="utf-8")
            ts_config.write_text(json.dumps(default_tsconfig, indent=2), encoding="utf-8")
            info["has_nextjs"] = True
            info["nextjs_dir"] = target_dir
        except Exception:
            pass

    return info


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

async def deploy_generated_project(
    mission_id: str,
    files: Dict[str, str],
    emit: Callable[..., Coroutine],
    base_storage: str = "storage/generated",
) -> Dict[str, Any]:
    """
    Write files to disk, validate, and attempt to start the backend & frontend.
    """
    label = "DEPLOY AGENT"
    color = "cyan"
    run_errors = []

    async def read_stream(stream, prefix):
        if not stream: return
        try:
            while True:
                line = await stream.readline()
                if not line: break
                text = line.decode('utf-8', errors='replace').strip()
                if text:
                    if "Error" in text or "Traceback" in text or "Exception" in text or "SyntaxError" in text or "Failed" in text:
                        run_errors.append(f"[{prefix}] {text}")
        except Exception:
            pass

    # Kill any previous processes running for this mission
    prev_list = _running_processes.pop(mission_id, [])
    if prev_list:
        await emit(label, f"Stopping {len(prev_list)} previous process(es) for mission '{mission_id}'...", color, "thought")
        for prev in prev_list:
            try:
                prev.terminate()
                await prev.wait()
            except Exception:
                pass

    # ── 1. Write all files to disk ──────────────────────────────────────────
    output_dir = Path(base_storage) / mission_id
    output_dir.mkdir(parents=True, exist_ok=True)

    await emit(label, f"━━ PHASE 5: DEPLOY & VALIDATE ━━", color, "system")
    await emit(label, f"Writing {len(files)} generated files to disk...", color, "action")
    await emit(label, f"Output directory: {output_dir.resolve()}", color, "thought")

    written = 0
    for rel_path, content in files.items():
        abs_path = output_dir / rel_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_text(content, encoding="utf-8", errors="replace")
        written += 1

    await emit(label, f"✓ {written} files written to: {output_dir.resolve()}", color, "result")

    # ── 2. Python syntax validation ──────────────────────────────────────────
    await emit(label, "Running Python compilation-level validation on all .py files...", color, "action")
    py_ok, py_err_count, py_errors = _validate_python_files(output_dir)

    if py_errors:
        await emit(label, f"⚠ Syntax validation: {py_ok} OK, {py_err_count} ERRORS", "amber", "system")
        for err in py_errors[:5]:
            await emit(label, f"  ✗ {err}", "rose", "system")
        if len(py_errors) > 5:
            await emit(label, f"  ... and {len(py_errors) - 5} more errors.", "rose", "system")
    else:
        await emit(label, f"✓ All {py_ok} Python file(s) passed syntax validation.", color, "result")

    # ── 3. Detect project structure ──────────────────────────────────────────
    project_info = _detect_project_type(output_dir)
    await emit(label, f"Project scan: {project_info['py_files']} Python files, {project_info['ts_files']} TypeScript files", color, "thought")
    await emit(label, f"FastAPI detected: {project_info['has_fastapi']} | Next.js detected: {project_info['has_nextjs']}", color, "thought")

    backend_url: Optional[str] = None
    frontend_url: Optional[str] = None
    active_processes: List[asyncio.subprocess.Process] = []

    # ── 4. Use LocalDeploymentAgent to deploy ────────────────────────────────
    from app.agents.deployment_agent import LocalDeploymentAgent
    import json
    
    # We create a dummy plan dict since we don't have the full ProjectPlan object here, but we can infer tech stack
    dummy_plan = {
        "project_name": mission_id,
        "tech_stack": {
            "backend": "FastAPI" if project_info["has_fastapi"] else "Unknown",
            "frontend": "Next.js" if project_info["has_nextjs"] else "Unknown",
        }
    }
    deploy_agent = LocalDeploymentAgent(str(output_dir), dummy_plan, emit)
    
    await emit(label, "Asking LocalDeploymentAgent to formulate deployment script...", color, "action")
    script_path = await deploy_agent.generate_deployment_script()
    
    if script_path:
        await emit(label, f"Executing generated deployment script: {script_path}", color, "action")
        try:
            # We run the script in a subprocess so it stays running
            proc = await asyncio.create_subprocess_exec(
                "bash", script_path,
                cwd=str(output_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            active_processes.append(proc)
            asyncio.create_task(read_stream(proc.stderr, "DeployAgent"))
            asyncio.create_task(read_stream(proc.stdout, "DeployAgent"))
            
            # Allow time for services to boot up
            await emit(label, "Waiting up to 60s for services to boot...", color, "thought")
            for _ in range(12):
                await asyncio.sleep(5)
                # Test the expected ports from the prompt constraint
                if backend_url is None and await _wait_for_port(9090, 1.0):
                    backend_url = "http://localhost:9090"
                    await emit(label, f"✓ Backend is LIVE at: {backend_url}", "emerald", "result")
                if frontend_url is None and await _wait_for_port(3100, 1.0):
                    frontend_url = "http://localhost:3100"
                    await emit(label, f"✓ Frontend is LIVE at: {frontend_url}", "emerald", "result")
                
                if backend_url and frontend_url:
                    break
            
            if not backend_url and project_info["has_fastapi"]:
                run_errors.append("[Backend] Failed to respond on port 9090 within timeout.")
                await emit(label, "⚠ Backend did not respond on expected port 9090.", "amber", "system")
            if not frontend_url and project_info["has_nextjs"]:
                run_errors.append("[Frontend] Failed to respond on port 3100 within timeout.")
                await emit(label, "⚠ Frontend did not respond on expected port 3100.", "amber", "system")
                
        except Exception as e:
            run_errors.append(f"[DeployAgent] {e}")
            await emit(label, f"✗ Deployment script execution failed: {e}", "rose", "system")
    else:
        run_errors.append("[DeployAgent] Failed to generate deployment script.")
        await emit(label, "⚠ LocalDeploymentAgent failed to produce a valid script.", "amber", "system")

    # Save active processes so we can stop them cleanly on next run
    if active_processes:
        _running_processes[mission_id] = active_processes

    # ── 6. Final report ──────────────────────────────────────────────────────
    await emit(label, "━━ BUILD REPORT ━━", color, "system")
    await emit(label, f"📁 Output Directory: {output_dir.resolve()}", "emerald", "result")
    await emit(label, f"📄 Files Written: {written}", "emerald", "result")
    await emit(label, f"🐍 Python Syntax: {py_ok} OK / {py_err_count} errors", "emerald" if not py_err_count else "amber", "result")

    if backend_url:
        await emit(label, f"🚀 Backend URL:   {backend_url}", "emerald", "result")
        await emit(label, f"📚 API Docs URL:  {backend_url}/docs", "emerald", "result")
    if frontend_url:
        await emit(label, f"🌐 Frontend URL:  {frontend_url}", "emerald", "result")

    if not backend_url and not frontend_url:
        await emit(label, f"ℹ Open the output directory in your editor to inspect the generated code.", "cyan", "result")

    return {
        "output_dir": str(output_dir.resolve()),
        "backend_url": backend_url,
        "frontend_url": frontend_url,
        "py_ok": py_ok,
        "py_errors": py_err_count,
        "validation_errors": py_errors[:10],
        "run_errors": run_errors[:20],
        "files_written": written,
    }
