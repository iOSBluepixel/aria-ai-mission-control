import json
from pathlib import Path

def test_detect():
    root = Path("/Users/rakeshjiyani/Downloads/workspace-2215a5a2-edd6-4228-8dee-99b7414ba237 2/mini-services/ai-engine/storage/generated/code-c4f64022")
    
    info = {
        "has_fastapi": False,
        "fastapi_entry": None,
        "has_nextjs": False,
        "nextjs_dir": None,
        "has_requirements": False,
        "requirements_path": None,
        "py_files": 0,
        "ts_files": 0,
    }

    for p in root.rglob("*.py"):
        info["py_files"] += 1
        content = p.read_text(errors="replace")
        if "FastAPI" in content or "from fastapi" in content.lower():
            info["has_fastapi"] = True
            if p.name in ("main.py", "app.py") and info["fastapi_entry"] is None:
                info["fastapi_entry"] = p

    for p in root.rglob("*.ts"):
        info["ts_files"] += 1
    for p in root.rglob("*.tsx"):
        info["ts_files"] += 1

    # Requirements
    for candidate in ["requirements.txt", "backend/requirements.txt"]:
        req = root / candidate
        if req.exists():
            info["has_requirements"] = True
            info["requirements_path"] = req
            break

    # Next.js
    for candidate in ["package.json", "frontend/package.json"]:
        pkg = root / candidate
        if pkg.exists():
            content = pkg.read_text(errors="replace")
            if "next" in content:
                info["has_nextjs"] = True
                info["nextjs_dir"] = pkg.parent
                break

    print("BEFORE AUTO-BOOTSTRAP SCAN:", info)
    
    # Auto-bootstrap Next.js config if we have TSX files but no package.json (Self-Healing)
    if not info["has_nextjs"] and info["ts_files"] > 0:
        target_dir = root / "frontend" if (root / "frontend").is_dir() else root
        pkg_json = target_dir / "package.json"
        ts_config = target_dir / "tsconfig.json"
        
        print("BOOTSTRAP DIRECTORY:", target_dir)
        print("PKG JSON PATH:", pkg_json)
        
        default_pkg = {
            "name": "nextjs-frontend",
            "version": "1.0.0",
            "private": True,
            "scripts": {
                "dev": "next dev",
                "build": "next build",
                "start": "next start"
            },
            "dependencies": {
                "react": "^18.2.0",
                "react-dom": "^18.2.0",
                "next": "^14.1.0",
                "lucide-react": "^0.300.0",
                "framer-motion": "^10.16.4"
            }
        }
        
        default_tsconfig = {
            "compilerOptions": {
                "target": "es5",
                "lib": ["dom", "dom.iterable", "esnext"],
                "allowJs": True,
                "skipLibCheck": True,
                "strict": False,
                "forceConsistentCasingInFileNames": True,
                "noEmit": True,
                "esModuleInterop": True,
                "module": "esnext",
                "moduleResolution": "node",
                "resolveJsonModule": True,
                "isolatedModules": True,
                "jsx": "preserve",
                "incremental": True,
                "paths": {
                    "@/*": ["./*"]
                }
            },
            "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx"],
            "exclude": ["node_modules"]
        }
        
        try:
            pkg_json.write_text(json.dumps(default_pkg, indent=2), encoding="utf-8")
            ts_config.write_text(json.dumps(default_tsconfig, indent=2), encoding="utf-8")
            info["has_nextjs"] = True
            info["nextjs_dir"] = target_dir
            print("✓ WRITTEN BOOTSTRAP CONFIGS")
        except Exception as e:
            print("✗ ERROR WRITING BOOTSTRAP:", e)

    print("AFTER AUTO-BOOTSTRAP:", info)

if __name__ == "__main__":
    test_detect()
