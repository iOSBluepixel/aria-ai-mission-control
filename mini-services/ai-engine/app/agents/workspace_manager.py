import os
import time
from typing import List
from app.agents.code_gen_orchestrator import GeneratedFile

class WorkspaceManager:
    """Manages writing generated code files to a local workspace directory."""
    
    def __init__(self, base_dir: str = "workspaces"):
        # We will put workspaces inside the ai-engine directory for safety
        self.base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", base_dir))
        os.makedirs(self.base_dir, exist_ok=True)
        
    def create_workspace(self, project_name: str) -> str:
        """Create a new timestamped workspace directory for a project."""
        safe_name = "".join(c if c.isalnum() else "_" for c in project_name).strip("_")
        timestamp = int(time.time())
        workspace_name = f"{safe_name}_{timestamp}"
        workspace_path = os.path.join(self.base_dir, workspace_name)
        os.makedirs(workspace_path, exist_ok=True)
        return workspace_path
        
    def write_files(self, workspace_path: str, files: List[GeneratedFile]) -> None:
        """Write a list of GeneratedFiles to the workspace directory."""
        for file in files:
            self.write_file(workspace_path, file.path, file.content)
            
    def write_file(self, workspace_path: str, file_path: str, content: str) -> None:
        """Write a single file to the workspace directory, creating intermediate folders as needed."""
        # Clean the file path
        clean_path = file_path.lstrip("/")
        full_path = os.path.join(workspace_path, clean_path)
        
        # Security: Ensure we are not writing outside the workspace
        if not os.path.abspath(full_path).startswith(os.path.abspath(workspace_path)):
            raise ValueError(f"Path traversal detected: {file_path}")
            
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)

    def read_file(self, workspace_path: str, file_path: str) -> str:
        """Read a file from the workspace."""
        clean_path = file_path.lstrip("/")
        full_path = os.path.join(workspace_path, clean_path)
        if not os.path.abspath(full_path).startswith(os.path.abspath(workspace_path)):
            raise ValueError(f"Path traversal detected: {file_path}")
        with open(full_path, "r", encoding="utf-8") as f:
            return f.read()
