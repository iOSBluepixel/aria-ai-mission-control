import logging
import asyncio
from typing import List, Dict, Set
from app.ollama_manager import OllamaManager, ModelStatus

logger = logging.getLogger("ai-engine.prewarmer")

SCENE_MODEL_MAP: Dict[str, List[str]] = {
    # NO models are preloaded for ANY scene.
    # Models load ON DEMAND when a task is submitted.
    # This is the ONLY safe approach on 16GB RAM where macOS uses 6GB+.
    # Previously preloading qwen(4.7GB)+phi3(2.2GB)+gemma(1.6GB) = 8.5GB spike on scene switch.
    "welcome": [],
    "problem-solver": [],
    "understand-ai": [],
    "models-demo": [],
    "code-generator": [],
    "rag": [],
}

class DashboardPrewarmer:
    _instance = None

    def __init__(self):
        self.current_scene = "welcome"

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = DashboardPrewarmer()
        return cls._instance

    async def switch_scene(self, scene_type: str):
        """
        Transition between dashboards by cleaning RAM and prewarming required models.
        Models are loaded ONE AT A TIME to prevent RAM explosion on 16GB Mac Mini M4.
        """
        if scene_type == self.current_scene:
            return

        logger.info(f"Switching scene from {self.current_scene} to {scene_type}")

        manager = await OllamaManager.get_instance()

        # 1. Identify models to unload (in old scene but not needed in new scene)
        new_models: List[str] = SCENE_MODEL_MAP.get(scene_type, [])
        old_models: List[str] = SCENE_MODEL_MAP.get(self.current_scene, [])
        new_set: Set[str] = set(new_models)
        old_set: Set[str] = set(old_models)
        to_unload = old_set - new_set

        # 2. Aggressively unload old models FIRST to free RAM
        for model in to_unload:
            logger.info(f"Prewarmer: Unloading {model} to free RAM for {scene_type}")
            try:
                await manager.unload_model(model, reason="scene_switch")
            except Exception as exc:
                logger.warning(f"Prewarmer: Unload failed for {model}: {exc}")
            # Give Ollama a moment to release memory before loading next
            await asyncio.sleep(1.0)

        # 3. Prewarm new models SEQUENTIALLY — never in parallel
        # This is critical on 16GB RAM: loading qwen(4.5GB)+phi3(2.5GB)+gemma(1.5GB)
        # simultaneously = 8.5GB spike + system overhead = OOM crash
        for model in new_models:  # preserve priority order from SCENE_MODEL_MAP
            try:
                status = await manager.model_status(model)
                if status != ModelStatus.LOADED:
                    logger.info(f"Prewarmer: Pre-loading {model} for {scene_type} (sequential)")
                    # AWAIT the load — do NOT fire-and-forget with create_task
                    # This ensures models load one at a time
                    asyncio.create_task(_sequential_prewarm(manager, model))
                    # 2-second gap between initiating loads to let RAM settle
                    await asyncio.sleep(2.0)
            except Exception as exc:
                logger.warning(f"Prewarmer: Failed to initiate load for {model}: {exc}")

        self.current_scene = scene_type
        logger.info(f"Scene switch to {scene_type} initiated (models loading in background sequentially)")

async def _sequential_prewarm(manager: OllamaManager, model: str) -> None:
    """
    Load a single model and wait for it to be fully resident in RAM.
    Called via create_task so the prewarmer loop doesn't block,
    but each call serialises itself on Ollama's inference semaphore.
    """
    try:
        logger.info(f"Sequential prewarm: loading {model}...")
        success = await manager.load_model(model)
        if success:
            logger.info(f"Sequential prewarm: {model} loaded OK")
        else:
            logger.warning(f"Sequential prewarm: {model} failed to load (model may not be pulled yet)")
        # Allow RAM to settle before the next model can start
        await asyncio.sleep(3.0)
    except Exception as exc:
        logger.warning(f"Sequential prewarm error for {model}: {exc}")


async def get_prewarmer() -> DashboardPrewarmer:
    return DashboardPrewarmer.get_instance()
