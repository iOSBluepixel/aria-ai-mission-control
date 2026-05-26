<![CDATA[<div align="center">

# 🤖 ARIA — AI Mission Control

### *Your Laptop Is a Team*

**A decentralized, fully-local multi-agent AI swarm orchestrator for complex problem solving, autonomous software engineering, and multimodal AI synthesis.**

[![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=next.js)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Ollama](https://img.shields.io/badge/Ollama-Local_Inference-ff6b35)](https://ollama.com/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python)](https://python.org/)
[![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)
[![100% Local](https://img.shields.io/badge/AI-100%25_Local-green)](https://ollama.com/)

> **Zero cloud dependency. Zero data sent to external servers. Your data stays on your device.**

</div>

---

## 📸 Screenshots

<table>
  <tr>
    <td align="center">
      <img src="public/screenshots/01-welcome.png" alt="Welcome / Dashboard" width="100%"/>
      <b>Mission Control Dashboard</b>
    </td>
    <td align="center">
      <img src="public/screenshots/02-problem-solver.png" alt="Problem Solver" width="100%"/>
      <b>Problem Solver — 16-Agent Swarm</b>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="public/screenshots/03-code-generator.png" alt="Code Generator" width="100%"/>
      <b>Autonomous Code Generator</b>
    </td>
    <td align="center">
      <img src="public/screenshots/04-rag.png" alt="RAG Knowledge Base" width="100%"/>
      <b>RAG — Local Knowledge Base</b>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="public/screenshots/05-understand-ai.png" alt="Understand AI" width="100%"/>
      <b>Understand AI — Parameter Lab</b>
    </td>
    <td align="center">
      <img src="public/screenshots/06-models-demo.png" alt="Models Demo" width="100%"/>
      <b>Models Demo — Multimodal Suite</b>
    </td>
  </tr>
</table>

---

## 🌟 Features

| Feature | Description |
|---|---|
| 🧠 **Multi-Agent Swarm** | 8 specialized AI agents (ARIA, SHIELD, VERIFY, DEPLOY, SCOUT, NEXUS, PIXEL, DIGEST) collaborate to solve complex problems |
| 🔧 **Autonomous Code Gen** | Full-stack app generation via a 4-stage pipeline: UI/UX → Core Logic → QA & Test → Deployment |
| 📚 **Local RAG Engine** | Upload PDFs, ingest documents into ChromaDB, then query with local LLMs — completely offline |
| 🎛️ **Understand AI Lab** | Live parameter comparison (Temperature, Top-K, Top-P, Context Window) across two model configs simultaneously |
| 🎨 **Multimodal Demo** | Generate AI voice (Kokoro), images (DreamShaper), and music (MusicGen) — all locally |
| 📊 **System Monitor** | Real-time RAM, CPU, model load status, and agent telemetry on every page |
| ⚡ **WebSocket Streaming** | Real-time agent thoughts, progress, and results streamed live to the UI |
| 🔒 **100% Private** | Zero bytes sent to external servers. All inference happens on your hardware via Ollama |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                      Next.js Frontend (Port 3000)                │
│  Welcome │ Problem Solver │ Code Gen │ RAG │ Understand AI │ Demo │
└────────────────────────┬─────────────────────────────────────────┘
                         │  REST + WebSocket
┌────────────────────────▼─────────────────────────────────────────┐
│              FastAPI Python Backend (Port 8080)                   │
│                                                                   │
│  ┌─────────────────┐  ┌──────────────────┐  ┌────────────────┐  │
│  │ SwarmOrchestrator│  │OrchestrationEngine│  │   RAGEngine    │  │
│  │  (8 AI Agents)  │  │ (Mission Lifecycle)│  │  (ChromaDB)   │  │
│  └────────┬────────┘  └────────┬─────────┘  └───────┬────────┘  │
│           │                    │                     │           │
│  ┌────────▼────────────────────▼─────────────────────▼────────┐  │
│  │              OllamaManager (Model Lifecycle & RAM)          │  │
│  └────────────────────────┬────────────────────────────────────┘  │
└───────────────────────────│──────────────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────────────┐
│                     Ollama (Local Inference)                      │
│   qwen2.5:7b │ phi3:mini │ deepseek-coder:6.7b │ gemma2:2b       │
│   llama3.2:3b │ moondream │ nomic-embed-text                     │
└──────────────────────────────────────────────────────────────────┘
```

---

## 📋 Prerequisites

Before setting up the project, ensure you have the following installed:

| Requirement | Version | Install |
|---|---|---|
| **Node.js** | ≥ 18.0 | [nodejs.org](https://nodejs.org/) |
| **npm** | ≥ 9.0 | Included with Node.js |
| **Python** | ≥ 3.10 | [python.org](https://python.org/) |
| **Ollama** | Latest | [ollama.com](https://ollama.com/) |
| **Git** | Latest | [git-scm.com](https://git-scm.com/) |

> **RAM Recommendation:** 16 GB+ RAM for comfortable multi-agent use. 8 GB minimum (with lightweight models only).

---

## 🚀 Installation & Setup

### Step 1 — Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd YOUR_REPO_NAME
```

### Step 2 — Install Ollama

Ollama is the local inference engine. It must be running before starting the app.

```bash
# macOS (recommended)
brew install ollama

# OR download from: https://ollama.com/download
```

Verify installation:
```bash
ollama --version
```

### Step 3 — Download AI Models

> ⚠️ **First-time model download may take 10–30 minutes depending on your internet speed.**  
> Total download size: ~15–18 GB for all models.

Pull the required models:

```bash
# Core reasoning model (4.5 GB) — used by Architect, DevOps, Product agents
ollama pull qwen2.5:7b

# Security & QA agent (2.5 GB)
ollama pull phi3:mini

# Code specialist (4.0 GB) — used by QA agent for code analysis
ollama pull deepseek-coder:6.7b

# Fast research & summarization (1.5 GB) — default FAST_TEST_MODE model
ollama pull gemma2:2b

# Lightweight research alternative (2.0 GB)
ollama pull llama3.2:3b

# Multimodal vision (2.0 GB) — used by UI/UX agent
ollama pull moondream

# Embedding model for RAG (500 MB) — required for document ingestion
ollama pull nomic-embed-text
```

Verify all models are downloaded:
```bash
ollama list
```

Start the Ollama server (it usually auto-starts, but if needed):
```bash
ollama serve
```

### Step 4 — Frontend Setup (Next.js)

```bash
# Install dependencies
npm install

# Set up the database (SQLite via Prisma)
cp .env.example .env
# Edit .env and set DATABASE_URL to your preferred path:
# DATABASE_URL=file:./db/app.db

# Push the database schema
npm run db:push

# Generate Prisma client
npm run db:generate
```

### Step 5 — Backend Setup (Python FastAPI)

```bash
cd mini-services/ai-engine

# Create a Python virtual environment
python3 -m venv venv

# Activate the virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt

# Return to project root
cd ../..
```

### Step 6 — Create Environment File

Create a `.env` file in the project root (copy from `.env.example`):

```bash
# .env (project root)
DATABASE_URL=file:./db/app.db
```

For the AI engine, optional cloud API keys (all optional — the system works fully offline):
```bash
# mini-services/ai-engine/.env (optional)
OLLAMA_BASE_URL=http://127.0.0.1:11434
AI_ENGINE_PORT=8080

# Optional cloud fallbacks (leave empty to use local Ollama only)
GROQ_API_KEY=
CEREBRAS_API_KEY=
SAMBANOVA_API_KEY=
```

---

## ▶️ Running the Project

### Option A — One-Command Startup (Recommended)

```bash
# From the project root
chmod +x start-services.sh
./start-services.sh
```

This will:
1. Kill any stale processes from previous runs
2. Start the Python FastAPI backend on `http://localhost:8080`
3. Wait for the backend to be healthy
4. Start the Next.js frontend on `http://localhost:3000`
5. Press `Ctrl+C` to stop all services

### Option B — Manual Startup (Two Terminals)

**Terminal 1 — Python Backend:**
```bash
cd mini-services/ai-engine
source venv/bin/activate
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8080 --reload
```

**Terminal 2 — Next.js Frontend:**
```bash
# From project root
npm run dev
```

### Verify Services Are Running

```bash
# Backend health check
curl http://localhost:8080/health

# Frontend
open http://localhost:3000
```

---

## 🧭 How to Use

### 1. Mission Control Dashboard (Welcome Tab)

- Opens at `http://localhost:3000`
- Shows real-time system stats: **RAM usage**, **CPU load**, **active models**, **agent count**
- Click **"INITIALIZE MISSION"** to start a swarm mission
- Status bar shows Ollama health, model count, and uptime

### 2. Problem Solver

Navigate to **Problem Solver** tab:
1. Type a complex problem or directive (e.g., _"Design a microservices architecture for a real-time payment system"_)
2. Click **SOLVE**
3. Watch 16 specialized agents analyze the problem in the **SWARM VIEW**
4. See real-time logs in the **SWARM LOG** panel on the right
5. Switch to **SYNTHESIS** view to see the final consolidated answer

### 3. Code Generator

Navigate to **Code Gen** tab:
1. Describe the app you want to build (e.g., _"A modern CRM with real-time analytics"_)
2. Click **INITIALIZE BUILD**
3. Watch the 4-stage pipeline execute:
   - 🎨 **UI/UX Design** — PIXEL agent designs the interface
   - ⚙️ **Core Logic** — ARIA agent writes the backend
   - ✅ **QA & Test** — VERIFY agent writes tests
   - 🚀 **Deployment** — DEPLOY agent creates CI/CD configs
4. Generated files appear live in the **WORKSPACE** panel
5. Use **LIVE PREVIEW** to see the generated app, **FILE TREE** to browse files

### 4. RAG — Knowledge Base

Navigate to **RAG** tab:
1. Go to **DOCUMENT INGEST** tab
2. Upload PDF files (technical docs, manuals, papers)
3. Switch to **QUERY & AI AGENT** tab
4. Ask questions about your documents
5. The system retrieves relevant chunks from ChromaDB and synthesizes answers using local LLMs
6. Use **DATABASE EXPLORER** to inspect stored chunks
7. View the **SEMANTIC PROXIMITY MAP** to visualize embedding distances

### 5. Understand AI

Navigate to **Understand AI** tab:
- **Configuration A vs B**: Set different parameters side by side
  - `Temperature` (0.0–2.0): Controls creativity/randomness
  - `Top K`: Limits vocabulary sampling pool
  - `Top P`: Nucleus sampling threshold
  - `Context Window`: Max tokens in context
- Enter a prompt and click **RUN COMPARISON**
- View **Token Metrics** and **Embedding Vector Space** visualization

### 6. Models Demo

Navigate to **Models Demo** tab:
- **HINGLISH ROAST**: Enter an occupation, get a humorous AI roast (Qwen2.5 + Kokoro TTS)
- **POSTER GEN**: Generate images from text prompts (DreamShaper 8 LCM)
- **MUSIC GEN**: Generate short music clips from text descriptions (MusicGen Small)
- All inference is local — the **"0 BYTES sent to external servers"** counter confirms privacy

---

## 🤖 AI Agents

| Agent | Name | Model | Role |
|---|---|---|---|
| 🏗️ **Architect** | ARIA | Qwen2.5 7B | System architecture & design |
| 🛡️ **Security** | SHIELD | Phi-3 Mini | Security audit & compliance |
| ✅ **QA** | VERIFY | DeepSeek Coder 6.7B | Quality assurance & testing |
| 🚀 **DevOps** | DEPLOY | Qwen2.5 7B | Infrastructure & deployment |
| 🔍 **Researcher** | SCOUT | Gemma 2B | Research & knowledge retrieval |
| 📋 **Product** | NEXUS | Qwen2.5 7B | Product strategy & requirements |
| 🎨 **UI/UX** | PIXEL | Moondream | Visual design & UX |
| 📝 **Summarizer** | DIGEST | Gemma 2B | Summarization & reporting |

> **Fast Test Mode**: By default `FAST_TEST_MODE = True` in `config.py`, which routes all agents to `gemma2:2b` for fast local testing. Set to `False` for production-quality outputs with specialized models.

---

## ⚙️ Configuration

### Model Configuration (`mini-services/ai-engine/app/config.py`)

```python
# Toggle fast testing mode (all agents use gemma2:2b)
FAST_TEST_MODE = True  # Set to False for specialized models

# RAM allocation
total_ram_gb: float = 16.0       # Your total RAM
reserved_system_gb: float = 4.0  # Reserved for OS + Next.js
max_model_ram_gb: float = 10.0   # Available for models
```

### Database (`prisma/schema.prisma`)

The project uses **SQLite** via Prisma ORM. Change the provider if you need PostgreSQL:

```prisma
datasource db {
  provider = "sqlite"   # or "postgresql"
  url      = env("DATABASE_URL")
}
```

Run migrations:
```bash
npm run db:migrate   # Create and apply migrations
npm run db:push      # Push schema without migrations (development)
npm run db:reset     # Reset and reseed the database
```

---

## 📦 Dependency Reference

### Frontend (`package.json`)

| Package | Purpose |
|---|---|
| `next` 16.x | React framework with App Router |
| `react` 19 | UI library |
| `@prisma/client` | Database ORM |
| `@tanstack/react-query` | Server state management |
| `@xyflow/react` | Agent swarm visualization (node graphs) |
| `framer-motion` | Animations |
| `@radix-ui/*` | Headless UI primitives |
| `recharts` | Charts & metrics |
| `socket.io-client` | WebSocket client |
| `zustand` | Client state management |
| `tailwindcss` 4 | Styling |
| `lucide-react` | Icons |
| `react-markdown` | Markdown rendering |
| `react-syntax-highlighter` | Code highlighting |

### Backend (`requirements.txt`)

| Package | Purpose |
|---|---|
| `fastapi` | REST API framework |
| `uvicorn[standard]` | ASGI server |
| `python-socketio` | WebSocket support |
| `ollama` | Ollama Python client |
| `crewai` | Multi-agent framework |
| `chromadb` | Vector database for RAG |
| `psutil` | System metrics (RAM, CPU) |
| `pydantic` | Data validation |
| `httpx` | Async HTTP client |
| `duckduckgo-search` | Web search for agents |

---

## 🔧 Useful Commands

```bash
# ── Development ────────────────────────────────────────────────────
npm run dev                    # Start frontend dev server (port 3000)
npm run build                  # Build production bundle
npm run lint                   # Run ESLint

# ── Database ───────────────────────────────────────────────────────
npm run db:push                # Push schema to database
npm run db:generate            # Generate Prisma client
npm run db:migrate             # Run migrations (production)
npm run db:reset               # Reset database (destructive!)

# ── Python Backend ─────────────────────────────────────────────────
cd mini-services/ai-engine
source venv/bin/activate
uvicorn app.main:app --reload --port 8080   # Start backend
pip install -r requirements.txt             # Install deps
pip install -r requirements.txt --upgrade  # Upgrade deps

# ── Ollama Models ──────────────────────────────────────────────────
ollama list                    # List downloaded models
ollama pull <model-name>       # Download a model
ollama rm <model-name>         # Remove a model
ollama serve                   # Start Ollama server manually

# ── Backend API (test endpoints) ───────────────────────────────────
curl http://localhost:8080/health            # Health check
curl http://localhost:8080/api/models        # List available models
curl http://localhost:8080/api/rag/stats     # RAG database stats
```

---

## 🌐 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Backend health check |
| `GET` | `/api/models` | List Ollama models & RAM usage |
| `POST` | `/api/agent/execute` | Execute a single agent |
| `POST` | `/api/agent/swarm` | Launch multi-agent swarm |
| `POST` | `/api/rag/upload` | Upload document for ingestion |
| `POST` | `/api/rag/search` | Semantic search |
| `POST` | `/api/rag/chat` | RAG-augmented chat |
| `GET` | `/api/rag/stats` | Vector store statistics |
| `GET` | `/api/system/metrics` | Real-time system metrics |
| `WS` | `/ws` | WebSocket for real-time events |

---

## 🐛 Troubleshooting

### Ollama not connecting
```bash
# Check if Ollama is running
ollama list

# Start it manually
ollama serve

# Verify the endpoint
curl http://localhost:11434/api/tags
```

### Backend fails to start
```bash
cd mini-services/ai-engine
source venv/bin/activate
pip install -r requirements.txt --upgrade
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8080
# Check terminal output for specific errors
```

### Frontend can't reach backend
- Ensure backend is running on `http://localhost:8080`
- Check `next.config.ts` for the proxy configuration
- Verify CORS is not blocking (backend allows all origins in dev)

### Out of memory / models not loading
- Set `FAST_TEST_MODE = True` in `config.py` to use only `gemma2:2b`
- Close other memory-heavy applications
- Reduce `max_model_ram_gb` in `config.py`

### ChromaDB / RAG errors
```bash
# If ChromaDB collection is corrupted, reset it:
# In the RAG tab UI, click "CLEAR DB"
# OR manually:
rm -rf mini-services/ai-engine/storage/chroma_db/
# Then restart the backend — it will recreate the collection
```

---

## 📁 Project Structure

```
.
├── src/
│   ├── app/
│   │   ├── api/                    # Next.js API routes (proxy to backend)
│   │   │   ├── agent/              # Agent execution endpoints
│   │   │   ├── monitor/            # System monitoring
│   │   │   ├── problem-solver/     # Problem solver routes
│   │   │   ├── rag/                # RAG pipeline routes
│   │   │   └── system/             # System info routes
│   │   ├── globals.css             # Global styles
│   │   ├── layout.tsx              # Root layout
│   │   └── page.tsx                # Main dashboard page (all tabs)
│   ├── components/
│   │   ├── agents/                 # Agent cards & status UI
│   │   ├── code-generator/         # Code gen pipeline UI
│   │   ├── mission-control/        # Mission control UI
│   │   ├── models-demo/            # Demo suite UI
│   │   ├── monitoring/             # System metrics UI
│   │   ├── problem-solver/         # Problem solver UI
│   │   ├── rag/                    # RAG workspace UI
│   │   ├── understand-ai/          # AI parameter lab UI
│   │   └── ui/                     # Shared shadcn/ui components
│   ├── hooks/                      # Custom React hooks
│   ├── lib/                        # Utility functions
│   ├── services/                   # API service clients
│   └── stores/                     # Zustand state stores
├── mini-services/
│   └── ai-engine/
│       ├── app/
│       │   ├── agents/             # AI agent implementations
│       │   │   ├── agent_system.py # SwarmOrchestrator
│       │   │   └── code_gen_orchestrator.py
│       │   ├── config.py           # Central configuration
│       │   ├── main.py             # FastAPI application
│       │   ├── memory/             # Agent memory management
│       │   ├── monitoring/         # System metrics (psutil)
│       │   ├── ollama_manager.py   # Model lifecycle & RAM management
│       │   ├── orchestration/      # Mission lifecycle engine
│       │   ├── prompts/            # Agent prompt templates
│       │   ├── rag/                # RAG engine (ChromaDB)
│       │   └── services/           # Supporting services
│       ├── requirements.txt        # Python dependencies
│       └── index.ts                # TypeScript bridge
├── prisma/
│   └── schema.prisma               # Database schema (SQLite)
├── public/
│   └── screenshots/                # UI screenshots
├── .env.example                    # Environment template
├── .gitignore
├── package.json
├── start-services.sh               # One-command startup script
├── next.config.ts
├── tailwind.config.ts
└── tsconfig.json
```

---

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch: `git checkout -b feature/amazing-feature`
3. Commit your changes: `git commit -m 'feat: add amazing feature'`
4. Push to the branch: `git push origin feature/amazing-feature`
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License.

---

## 🙏 Acknowledgements

- [Ollama](https://ollama.com/) — Local LLM inference engine
- [CrewAI](https://crewai.com/) — Multi-agent framework
- [ChromaDB](https://www.trychroma.com/) — Vector database
- [Next.js](https://nextjs.org/) — React framework
- [FastAPI](https://fastapi.tiangolo.com/) — Python web framework
- [shadcn/ui](https://ui.shadcn.com/) — UI components
- [Radix UI](https://radix-ui.com/) — Headless UI primitives

---

<div align="center">

**Built with ❤️ | 100% Local AI | Zero Cloud Dependency**

</div>
]]>
