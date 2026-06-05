import sys
import os

sys.path.insert(0, '/Users/rakeshjiyani/Downloads/workspace-2215a5a2-edd6-4228-8dee-99b7414ba237 2/mini-services/ai-engine/storage/generated/code-89b6fafe')
os.environ.setdefault('DATABASE_URL', 'sqlite+aiosqlite:///./erp.db')
os.environ.setdefault('SECRET_KEY', 'erp-secret-key-change-in-production')

try:
    from app.main import app
    print("✓ Successfully imported app.main:app without any ImportError!")
except Exception as e:
    print("✗ Failed to import app.main:app!")
    import traceback
    traceback.print_exc()
