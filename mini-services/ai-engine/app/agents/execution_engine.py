import asyncio
import os
import subprocess
from dataclasses import dataclass
from typing import Optional

@dataclass
class ExecutionResult:
    command: str
    exit_code: int
    stdout: str
    stderr: str
    timeout_reached: bool = False

class ExecutionEngine:
    """Runs shell commands in the workspace directory to verify generated code."""

    def __init__(self, workspace_path: str):
        self.workspace_path = workspace_path

    async def run_command(self, command: str, timeout: int = 60) -> ExecutionResult:
        """Run a shell command asynchronously and capture its output."""
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=self.workspace_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(process.communicate(), timeout=timeout)
                stdout = stdout_bytes.decode('utf-8', errors='replace')
                stderr = stderr_bytes.decode('utf-8', errors='replace')
                
                return ExecutionResult(
                    command=command,
                    exit_code=process.returncode or 0,
                    stdout=stdout,
                    stderr=stderr
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.communicate()
                return ExecutionResult(
                    command=command,
                    exit_code=-1,
                    stdout="",
                    stderr=f"Command timed out after {timeout} seconds.",
                    timeout_reached=True
                )
        except Exception as e:
            return ExecutionResult(
                command=command,
                exit_code=-1,
                stdout="",
                stderr=f"Failed to execute command: {str(e)}"
            )

    async def run_npm_build(self, frontend_dir: str = "frontend") -> ExecutionResult:
        """Run npm install and npm run build in the frontend directory."""
        full_dir = os.path.join(self.workspace_path, frontend_dir)
        if not os.path.exists(full_dir):
            return ExecutionResult("npm build", -1, "", f"Directory {frontend_dir} does not exist.")
            
        # First install
        install_res = await self.run_command(f"cd {frontend_dir} && npm install", timeout=120)
        if install_res.exit_code != 0:
            return install_res
            
        # Then build
        return await self.run_command(f"cd {frontend_dir} && npm run build", timeout=120)

    async def run_python_syntax_check(self) -> ExecutionResult:
        """Run python -m py_compile on all python files."""
        return await self.run_command('find . -name "*.py" -exec python -m py_compile {} +', timeout=30)
