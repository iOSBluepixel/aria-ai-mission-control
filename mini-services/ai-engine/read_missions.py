import sys
from pathlib import Path

# Add app to path
sys.path.append("/Users/rakeshjiyani/Downloads/workspace-2215a5a2-edd6-4228-8dee-99b7414ba237 2/mini-services/ai-engine")

from app.main import _code_gen_missions

print("TOTAL CODE GEN MISSIONS:", len(_code_gen_missions))
for mid, m in _code_gen_missions.items():
    print(f"\n--- Mission {mid} ---")
    print("Prompt:", m.get("prompt"))
    print("Status:", m.get("status"))
    print("Output Dir:", m.get("output_dir"))
    print("Preview URL:", m.get("preview_url"))
    print("Backend URL:", m.get("backend_url"))
    print("Frontend URL:", m.get("frontend_url"))
    print("Validation:", m.get("validation"))
