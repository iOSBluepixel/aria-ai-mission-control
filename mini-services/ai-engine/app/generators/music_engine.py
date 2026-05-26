import sys
import os
import torch
import numpy as np
import scipy.io.wavfile as wav
import gc
from transformers import AutoProcessor, MusicgenForConditionalGeneration

MODEL_DIR = os.path.expanduser("~/ARIA-Presentation/models/musicgen-small")

def generate_music(prompt, output_path="/tmp/music_output.wav"):
    print(f"🎸 Initializing MusicGen-Small Engine...")
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    
    try:
        processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
        model = MusicgenForConditionalGeneration.from_pretrained(MODEL_DIR, local_files_only=True).to(device)
        
        print(f"🎵 Composing Style: {prompt}")
        inputs = processor(text=[prompt], padding=True, return_tensors="pt").to(device)
        
        with torch.no_grad():
            audio = model.generate(**inputs, max_new_tokens=512) # ~10 seconds
            
        samples = audio[0, 0].cpu().numpy()
        samples = samples / np.max(np.abs(samples))
        samples_int = (samples * 32767).astype(np.int16)
        
        wav.write(output_path, 32000, samples_int)
        print(f"✅ Success: Music saved to {output_path}")
        return True
        
    except Exception as e:
        print(f"❌ Critical Error in Music Engine: {e}")
        return False
    finally:
        if 'model' in locals(): del model
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
        gc.collect()

if __name__ == "__main__":
    style = sys.argv[1] if len(sys.argv) > 1 else "upbeat electronic music"
    generate_music(style)
