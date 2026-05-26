import os
import logging
import httpx
import asyncio
import time
from typing import Dict, Any, Callable, Coroutine
from app.ollama_manager import OllamaManager
from app.config import GROQ_API_KEY, CEREBRAS_API_KEY, SAMBANOVA_API_KEY

logger = logging.getLogger("ai-engine.deployment_agent")

class LocalDeploymentAgent:
    """
    Agent responsible for analyzing the generated workspace and figuring out how
    to deploy the database, start the backend, host the frontend, and other services.
    It generates a deployment script (deploy.sh) and checks if the services are running.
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

    async def _call_llm(self, system: str, prompt: str) -> str:
        # Check cloud LLM providers
        providers = []
        if CEREBRAS_API_KEY:
            providers.append("cerebras")
        if GROQ_API_KEY:
            providers.append("groq")
        if SAMBANOVA_API_KEY:
            providers.append("sambanova")

        for provider in providers:
            try:
                if provider == "cerebras":
                    endpoint = "https://api.cerebras.ai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {CEREBRAS_API_KEY}",
                        "Content-Type": "application/json"
                    }
                    model = "llama3.1-8b"
                elif provider == "groq":
                    endpoint = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {GROQ_API_KEY}",
                        "Content-Type": "application/json"
                    }
                    model = "llama-3.1-8b-instant"
                else: # sambanova
                    endpoint = "https://api.sambanova.ai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {SAMBANOVA_API_KEY}",
                        "Content-Type": "application/json"
                    }
                    model = "Meta-Llama-3.3-70B-Instruct"

                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.15,
                    "max_tokens": 4096
                }

                await self._log(f"⚡ Calling remote {provider.upper()} ({model}) for deployment script...", "system")
                async with httpx.AsyncClient(timeout=60.0) as client:
                    resp = await client.post(endpoint, headers=headers, json=payload)
                    if resp.status_code == 200:
                        return resp.json()["choices"][0]["message"]["content"]
                    else:
                        await self._log(f"⚠ {provider.upper()} returned status {resp.status_code}: {resp.text[:200]}", "system")
            except Exception as e:
                await self._log(f"⚠ Failed to call {provider.upper()}: {e}", "system")

        # Fallback to Ollama
        await self._log("⚡ Falling back to local Ollama (qwen2.5:7b) for deployment script...", "system")
        ollama = await OllamaManager.get_instance()
        result = await ollama.generate(
            model="qwen2.5:7b",
            prompt=prompt,
            system=system,
            options={"temperature": 0.2, "num_predict": 4096}
        )
        return result.text

    async def generate_deployment_script(self) -> str:
        """
        Ask the LLM (DevOps Engineer) to generate a shell script to deploy the project locally.
        """
        logger.info(f"LocalDeploymentAgent generating deploy script for {self.workspace_path}")
        try:
            # Simple summary of what's in the workspace
            workspace_files = []
            for root, _, files in os.walk(self.workspace_path):
                for file in files:
                    if ".git" in root or "node_modules" in root or "venv" in root:
                        continue
                    rel_dir = os.path.relpath(root, self.workspace_path)
                    workspace_files.append(os.path.join(rel_dir, file) if rel_dir != "." else file)
                    
            files_list = "\n".join(workspace_files)
            
            system = (
                "You are an elite DevOps Engineer. "
                "Your job is to write a highly robust, cross-platform (macOS/Linux) bash script (`deploy.sh`) "
                "to install dependencies and start a web application on localhost.\n"
                "Constraints:\n"
                "- Run background processes with `&` and save their PIDs so they can be managed if needed.\n"
                "- DO NOT USE `read` or any blocking interactive prompts.\n"
                "- Output exactly ONE bash script wrapped in ```bash ... ```.\n"
                "- Start the backend on port 9100 and frontend on port 3100 if applicable."
            )
            
            prompt = (
                f"Project Name: {self.plan_json.get('project_name', 'Unknown')}\n"
                f"Tech Stack: {self.plan_json.get('tech_stack', {})}\n\n"
                f"Workspace Files:\n{files_list}\n\n"
                "Please generate a complete `deploy.sh` script to be run from the root of this workspace. "
                "Include `pip install` or `npm install` where appropriate."
            )
            
            content = await self._call_llm(system, prompt)
            content = content.strip()
            
            # Extract bash script
            import re
            match = re.search(r'```(?:bash|sh)?\s*([\s\S]*?)\s*```', content)
            if match:
                script = match.group(1).strip()
            else:
                script = content
                
            # Write it to workspace
            script_path = os.path.join(self.workspace_path, "deploy.sh")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(script)
                
            os.chmod(script_path, 0o755)
            return script_path
            
        except Exception as e:
            logger.error(f"DeploymentAgent failed to generate script: {e}")
            await self._log(f"✗ Deployment script generation failed: {e}", "system")
            return ""
