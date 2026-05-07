# Task: Create Ollama Manager Module

## Summary
Created `/home/z/my-project/mini-services/ai-engine/app/ollama_manager.py` — the core module managing Ollama model lifecycle, RAM management, and inference.

## Key Design Decisions

### Singleton Pattern
- `OllamaManager` uses async double-checked locking singleton via `get_instance()`
- Lazy initialization: HTTP client, health loop, sweeper, and queue worker start on first access
- `get_instance_sync()` for modules that need a reference without awaiting

### Sequential Inference Queue
- All inference requests go through `asyncio.Queue[InferenceRequest]`
- Single `_inference_worker` consumes the queue
- `asyncio.Semaphore(max_concurrent=1)` enforces the hardware constraint
- Non-streaming requests use `asyncio.Future` for result passing
- Streaming requests use `asyncio.Queue[Optional[StreamChunk]]` — `None` is the sentinel

### RAM Management
- `available_ram_gb = total - reserved_system - safety_margin - used_by_loaded_models`
- `_ensure_ram()` evicts LRU models (sorted by `last_used_at`) until enough space is free
- `_idle_sweeper_loop()` runs every 30s, unloading models idle > `unload_idle_after_seconds`
- Model load triggers `_ensure_ram()` first — if RAM can't be freed, load fails

### Model Lifecycle
- `load_model()`: sends a minimal `/api/generate` with `num_predict:1` to trigger lazy load
- `unload_model()`: sends `/api/generate` with `keep_alive:0` to release from memory
- Tracks `LoadedModelInfo` per model: load time, last used, inference count, total seconds

### Streaming Support
- `generate_stream()` is an `AsyncGenerator[StreamChunk, None]`
- Uses `httpx.AsyncClient.stream()` with line-by-line JSON parsing
- Each line becomes a `StreamChunk` pushed to the request's queue
- Consumer reads until `None` sentinel

### Fallback / Mock Responses
- When Ollama is unhealthy, `_mock_response()` returns role-appropriate deterministic text
- Each of the 8 roles (architect, security, qa, devops, researcher, product, uiux, summarizer) has unique mock content
- Also attempts fallback model (from `ROLE_MODEL_MAP`) if primary fails to load

### Activity Feed
- `_emit_activity()` fires events for: manager_started/stopped, model_loading/loaded/unloaded, inference_queued/started/completed, mock_response
- External modules register callbacks via `register_activity_callback()`

### Health Checks
- `check_health()` hits `/api/tags` with 5s timeout
- Background `_health_check_loop()` runs every `health_check_interval` seconds
- Health status is checked before inference — unhealthy → mock fallback
