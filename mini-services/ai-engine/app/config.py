"""
AI Mission Control Engine - Configuration
Centralized configuration for the entire backend system.
"""

import os
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class OllamaConfig:
    """Ollama server configuration"""
    base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    timeout: int = None  # None allows indefinite generation for large JSONs
    max_concurrent: int = 1  # Sequential execution (hardware constraint)
    health_check_interval: int = 30  # seconds


@dataclass
class ModelConfig:
    """Model definitions with RAM estimates and role assignments"""
    name: str
    ram_required_gb: float
    quantization: str
    roles: List[str]
    description: str = ""


@dataclass
class MemoryConfig:
    """Memory/RAM management configuration"""
    total_ram_gb: float = 16.0
    reserved_system_gb: float = 4.0  # Keep for OS + Next.js
    max_model_ram_gb: float = 10.0  # Max for models
    safety_margin_gb: float = 2.0
    unload_idle_after_seconds: int = 300  # 5 minutes
    preload_models: List[str] = field(default_factory=lambda: [])


# Model definitions for the 8 agents
MODEL_DEFINITIONS: Dict[str, ModelConfig] = {
    "qwen2.5:7b": ModelConfig(
        name="qwen2.5:7b",
        ram_required_gb=4.5,
        quantization="Q4_K_M",
        roles=["architect", "devops", "product"],
        description="General-purpose reasoning, architecture, strategy",
    ),
    "phi3:mini": ModelConfig(
        name="phi3:mini",
        ram_required_gb=2.5,
        quantization="Q4_K_M",
        roles=["security", "qa"],
        description="Fast security analysis, test generation",
    ),
    "deepseek-coder:6.7b": ModelConfig(
        name="deepseek-coder:6.7b",
        ram_required_gb=4.0,
        quantization="Q4_K_M",
        roles=["qa"],
        description="Code analysis, test generation, debugging",
    ),
    "gemma2:2b": ModelConfig(
        name="gemma2:2b",
        ram_required_gb=1.5,
        quantization="Q4_K_M",
        roles=["researcher", "summarizer"],
        description="Fast research, summarization, lightweight tasks",
    ),
    "moondream:latest": ModelConfig(
        name="moondream:latest",
        ram_required_gb=2.0,
        quantization="Q4_K_M",
        roles=["uiux"],
        description="Lightweight Multimodal - visual design analysis",
    ),
    "llama3.2:3b": ModelConfig(
        name="llama3.2:3b",
        ram_required_gb=2.0,
        quantization="Q4_K_M",
        roles=["researcher", "summarizer"],
        description="Lightweight alternative for research tasks",
    ),
}

# Set this to True to force ALL agents to use the fastest possible model locally (gemma2:2b) 
# This is perfect for rapidly testing the execution pipeline locally.
FAST_TEST_MODE = True

# Read Cloud Provider API Keys from environment
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
CEREBRAS_API_KEY = os.getenv("CEREBRAS_API_KEY", "").strip()
SAMBANOVA_API_KEY = os.getenv("SAMBANOVA_API_KEY", "").strip()

# Role to model mapping (primary + fallback)
ROLE_MODEL_MAP: Dict[str, Dict[str, str]] = {
    "architect": {"primary": "qwen2.5:7b", "fallback": "llama3.2:3b"},
    "security": {"primary": "phi3:mini", "fallback": "gemma2:2b"},
    "qa": {"primary": "deepseek-coder:6.7b", "fallback": "phi3:mini"},
    "devops": {"primary": "qwen2.5:7b", "fallback": "llama3.2:3b"},
    "researcher": {"primary": "gemma2:2b", "fallback": "llama3.2:3b"},
    "product": {"primary": "qwen2.5:7b", "fallback": "llama3.2:3b"},
    "uiux": {"primary": "qwen2.5:7b", "fallback": "llama3.2:3b"},
    "summarizer": {"primary": "gemma2:2b", "fallback": "llama3.2:3b"},
}

# Keep ROLE_MODEL_MAP local-only so fallback to Ollama uses correct local names.
# Groq model routing is computed dynamically inside the orchestrator client.
if FAST_TEST_MODE:
    for role in ROLE_MODEL_MAP:
        ROLE_MODEL_MAP[role] = {"primary": "gemma2:2b", "fallback": "gemma2:2b"}

# Agent definitions matching the frontend
AGENT_DEFINITIONS = {
    "architect": {
        "id": "architect-1",
        "name": "ARIA",
        "role": "architect",
        "model": "Qwen2.5 7B",
        "color": "cyan",
        "icon": "🏗️",
        "task": "System Architecture Design",
    },
    "security": {
        "id": "security-1",
        "name": "SHIELD",
        "role": "security",
        "model": "Phi-3 Mini",
        "color": "rose",
        "icon": "🛡️",
        "task": "Security Audit & Compliance",
    },
    "qa": {
        "id": "qa-1",
        "name": "VERIFY",
        "role": "qa",
        "model": "DeepSeek Coder 6.7B",
        "color": "emerald",
        "icon": "✅",
        "task": "Quality Assurance & Testing",
    },
    "devops": {
        "id": "devops-1",
        "name": "DEPLOY",
        "role": "devops",
        "model": "Qwen2.5 7B",
        "color": "amber",
        "icon": "🚀",
        "task": "Infrastructure & Deployment",
    },
    "researcher": {
        "id": "researcher-1",
        "name": "SCOUT",
        "role": "researcher",
        "model": "Gemma 2B",
        "color": "violet",
        "icon": "🔍",
        "task": "Research & Knowledge Retrieval",
    },
    "product": {
        "id": "product-1",
        "name": "NEXUS",
        "role": "product",
        "model": "Qwen2.5 7B",
        "color": "cyan",
        "icon": "📋",
        "task": "Product Strategy & Requirements",
    },
    "uiux": {
        "id": "uiux-1",
        "name": "PIXEL",
        "role": "uiux",
        "model": "Llava 7B",
        "color": "violet",
        "icon": "🎨",
        "task": "UI/UX Design & Experience",
    },
    "summarizer": {
        "id": "summarizer-1",
        "name": "DIGEST",
        "role": "summarizer",
        "model": "Gemma 2B",
        "color": "emerald",
        "icon": "📝",
        "task": "Summarization & Reporting",
    },
}


@dataclass
class RAGConfig:
    """RAG pipeline configuration"""
    chroma_persist_dir: str = os.getenv("CHROMA_DIR", "./storage/chroma_db")
    collection_name: str = "mission_knowledge"
    embedding_model: str = "nomic-embed-text"  # Small embedding model
    synthesis_model: str = "qwen2.5:7b"  # Default synthesis/chat model
    chunk_size: int = 512
    chunk_overlap: int = 50
    max_results: int = 5
    similarity_threshold: float = 0.3


@dataclass
class AppConfig:
    """Master application configuration"""
    port: int = int(os.getenv("AI_ENGINE_PORT", "8080"))
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"
    ollama: OllamaConfig = field(default_factory=OllamaConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    rag: RAGConfig = field(default_factory=RAGConfig)


# Singleton config
config = AppConfig()
