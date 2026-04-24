"""
run.py — Start the Chart Recommendation API server.

Usage:
    python run.py
    python run.py --host 0.0.0.0 --port 8000 --reload

Environment variables (can also set in .env):
    GGUF_MODEL_PATH   Path to your downloaded .gguf model file
                      Default: ./models/model.gguf

Example full workflow:
    # Step 1: Download a model
    python scripts/download_model.py --model phi3

    # Step 2: Set model path
    export GGUF_MODEL_PATH=./models/Phi-3-mini-4k-instruct-q4.gguf

    # Step 3: Start the server
    python run.py

    # Step 4: Test it
    python scripts/test_api.py --form sample_data/F0000080_sample.json
"""

import argparse
import os
import sys
from pathlib import Path


def check_model():
    model_path = os.environ.get("GGUF_MODEL_PATH", "./models/model.gguf")
    if not Path(model_path).exists():
        print("\n⚠️  Model file not found!")
        print(f"   Expected at: {model_path}")
        print("\n📥 Download a model first:")
        print("   python scripts/download_model.py --list")
        print("   python scripts/download_model.py --model phi3   # recommended")
        print("\n   Then set the path:")
        print("   export GGUF_MODEL_PATH=./models/Phi-3-mini-4k-instruct-q4.gguf")
        print("\nOr set GGUF_MODEL_PATH in your .env file.\n")
        sys.exit(1)
    print(f"✅ Model found: {model_path}")
    return model_path


def load_env():
    """Load .env file if it exists."""
    env_file = Path(".env")
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, val = line.partition("=")
                    os.environ.setdefault(key.strip(), val.strip())
        print("✅ Loaded .env")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start Chart Recommendation API")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true", help="Auto-reload on code change")
    parser.add_argument("--skip-model-check", action="store_true")
    args = parser.parse_args()

    load_env()

    if not args.skip_model_check:
        check_model()

    try:
        import uvicorn
    except ImportError:
        print("❌ uvicorn not installed. Run: pip install uvicorn")
        sys.exit(1)

    print(f"\n🚀 Starting Chart Recommendation API")
    print(f"   Host    : {args.host}")
    print(f"   Port    : {args.port}")
    print(f"   Docs    : http://localhost:{args.port}/docs")
    print(f"   Health  : http://localhost:{args.port}/health\n")

    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info"
    )
