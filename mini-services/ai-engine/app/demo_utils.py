import os
import subprocess
import sys
import json
import asyncio
import logging

logger = logging.getLogger("ai-engine.demo_utils")

# Paths to reference scripts
# Paths to project-internal scripts
GENERATORS_DIR = os.path.dirname(os.path.abspath(__file__))
MUSIC_GEN_SCRIPT = os.path.join(GENERATORS_DIR, "generators/music_engine.py")
VOICE_GEN_SCRIPT = os.path.join(GENERATORS_DIR, "generators/roast_voice.py")
IMAGE_GEN_SCRIPT = os.path.join(GENERATORS_DIR, "generators/image_engine.py")

PYTHON_EXE = os.path.expanduser("~/ARIA-Presentation/venv/bin/python3")

async def generate_music(prompt: str):
    logger.info(f"Generating music for: {prompt}")
    process = await asyncio.create_subprocess_exec(
        PYTHON_EXE, MUSIC_GEN_SCRIPT, prompt,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()
    if process.returncode != 0:
        logger.error(f"Music generation failed: {stderr.decode()}")
        return None
    return "/tmp/music_output.wav"

async def generate_voice(text: str):
    logger.info(f"Generating voice for: {text[:50]}...")
    process = await asyncio.create_subprocess_exec(
        PYTHON_EXE, VOICE_GEN_SCRIPT, text,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()
    if process.returncode != 0:
        logger.error(f"Voice generation failed: {stderr.decode()}")
        return None
    return "/tmp/roast.wav"

async def generate_image(prompt: str):
    logger.info(f"Generating image for: {prompt}")
    
    # Split negative prompt if present (case-insensitive)
    main_prompt = prompt
    neg_prompt = ""
    
    # Search for common negative prompt markers
    lower_prompt = prompt.lower()
    markers = ["negative prompt:", "negative prompt", "neg prompt:"]
    
    for marker in markers:
        if marker in lower_prompt:
            idx = lower_prompt.find(marker)
            main_prompt = prompt[:idx].strip()
            # Remove the marker itself from the negative part
            neg_part = prompt[idx + len(marker):].strip()
            # Strip leading colon if exists
            if neg_part.startsWith(':'): neg_part = neg_part[1:].strip()
            neg_prompt = neg_part
            break

    args = [PYTHON_EXE, IMAGE_GEN_SCRIPT, main_prompt]
    if neg_prompt:
        args.append(neg_prompt)

    process = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()
    if process.returncode != 0:
        err_msg = stderr.decode()
        logger.error(f"Image generation failed: {err_msg}")
        return {"error": err_msg}
    return {"file": "/tmp/poster.png"}
