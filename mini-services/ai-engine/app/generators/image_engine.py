import sys
import os
import torch
import gc
from diffusers import StableDiffusionPipeline, LCMScheduler

MODEL_DIR = os.path.expanduser("~/ARIA-Presentation/models/dreamshaper-8-lcm")

def generate_image(prompt, output_path="/tmp/poster.png", negative_prompt=None):
    print(f"🎨 Initializing DreamShaper Diffusion Engine...")
    
    # Use float32 for MPS (stability), float16 for CUDA/CPU
    dtype = torch.float32 if torch.backends.mps.is_available() else torch.float16
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    
    try:
        pipe = StableDiffusionPipeline.from_pretrained(
            MODEL_DIR,
            torch_dtype=dtype,
            local_files_only=True,
            safety_checker=None,
            feature_extractor=None
        ).to(device)
        
        pipe.scheduler = LCMScheduler.from_config(pipe.scheduler.config)
        
        print(f"🎬 Prompt: {prompt}")
        if negative_prompt:
            print(f"🚫 Negative Prompt: {negative_prompt}")

        # OPTIMIZED SETTINGS FOR DREAMSHAPER 8 LCM
        # Steps: 10, CFG: 1.8, Res: 768x768
        # Adding strong composition weighting as requested
        composition_boost = "(animal exactly in side profile:1.5), (single centered subject:1.5), (museum catalog photography:1.2)"
        final_prompt = f"{prompt}, {composition_boost}"

        image = pipe(
            prompt=final_prompt,
            negative_prompt=negative_prompt,
            num_inference_steps=10,
            guidance_scale=1.8,
            height=512,
            width=512
        ).images[0]
        
        if os.path.exists(output_path):
            os.remove(output_path)
        image.save(output_path)
        print(f"✅ Success: Image saved to {output_path}")
        return True
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        sys.stderr.write(f"❌ Critical Error in Image Engine: {e}\n{error_trace}\n")
        return False
    finally:
        if 'pipe' in locals(): del pipe
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
        gc.collect()

if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "a futuristic city"
    n = sys.argv[2] if len(sys.argv) > 2 else None
    generate_image(p, negative_prompt=n)
