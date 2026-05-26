import sys
import os
import torch
import soundfile as sf
import gc
from kokoro import KModel, KPipeline

# Paths to models
MODEL_DIR = os.path.expanduser("~/ARIA-Presentation/models/kokoro-82m")
CONFIG_PATH = os.path.join(MODEL_DIR, "config.json")
WEIGHTS_PATH = os.path.join(MODEL_DIR, "kokoro-v1_0.pth")
VOICE_PATH = os.path.join(MODEL_DIR, "voices", "am_adam.pt")

def phonetic_preprocess(text):
    """
    Optimize Hinglish text for the Hindi ('h') Kokoro model.
    The Hindi model handles Hindi words natively, but we still use 
    punctuation for better pausing and delivery.
    """
    # Inject micro-pauses at punctuation for impact
    # More aggressive for Hinglish roast vibe
    processed = text.replace("!", "!!... ").replace("?", "??... ")
    processed = processed.replace(".", "... ").replace(",", ",... ")
    return processed

def generate_roast_voice(text, output_path="/tmp/roast.wav"):
    print(f"📦 Initializing Native Hinglish (Hindi) Kokoro-82M Voice Engine...")
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    
    # Preprocess for better delivery
    optimized_text = phonetic_preprocess(text)
    print(f"🎙️ Optimized Input: {optimized_text[:100]}...")
    
    try:
        # Load local model
        model = KModel(config=CONFIG_PATH, model=WEIGHTS_PATH).to(device).eval()
        
        # USE HINDI ('h') FOR BETTER HINGLISH PHONETICS
        pipeline = KPipeline(lang_code='h', model=model, device=device)
        
        # Load voice tensor (Hindi voices like 'hm_omega' or 'hf_alpha' are best, 
        # but we can try to use 'am_adam' as it's a very clear base voice)
        # Actually, let's see if there's a Hindi voice available.
        voice_path = os.path.join(MODEL_DIR, "voices", "hm_omega.pt")
        if not os.path.exists(voice_path):
            voice_path = VOICE_PATH # Fallback to adam
            
        voice_tensor = torch.load(voice_path, map_location=device, weights_only=True)
        pipeline.voices['custom'] = voice_tensor
        
        print(f"🔊 Synthesizing with Native Hindi Phonetics...")
        generator = pipeline(optimized_text, voice='custom', speed=1.0, split_pattern=r'[,.!?\n]+')
        
        audio_chunks = []
        for _, _, audio in generator:
            audio_chunks.append(audio)
            
        if audio_chunks:
            import numpy as np
            final_audio = np.concatenate(audio_chunks)
            sf.write(output_path, final_audio, 24000)
            print(f"✅ Success: Voice saved to {output_path}")
            return True
        else:
            print("❌ Error: No audio generated")
            return False
            
    except Exception as e:
        print(f"❌ Critical Error in Voice Engine: {e}")
        return False
    finally:
        # Cleanup
        if 'pipeline' in locals(): del pipeline
        if 'model' in locals(): del model
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
        gc.collect()

if __name__ == "__main__":
    input_text = sys.argv[1] if len(sys.argv) > 1 else "Arre bhai, code toh likh le pehle!"
    generate_roast_voice(input_text)
