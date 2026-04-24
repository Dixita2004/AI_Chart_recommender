"""
download_model.py
Downloads a Q4_K_M GGUF model from HuggingFace Hub into the ./models/ directory.

Usage:
    python scripts/download_model.py --model phi3
    python scripts/download_model.py --model mistral
    python scripts/download_model.py --model qwen
    python scripts/download_model.py --model tinyllama   # smallest/fastest

No HuggingFace account needed for these public models.
"""

import argparse
import os
import sys
from pathlib import Path

# ─── Model Registry ───────────────────────────────────────────────────────────
# Each entry: (repo_id, filename, description)
MODELS = {
    "tinyllama": (
        "TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF",
        "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
        "TinyLlama 1.1B — fastest, lowest RAM (~700MB). Good for testing."
    ),
    "phi3": (
        "microsoft/Phi-3-mini-4k-instruct-gguf",
        "Phi-3-mini-4k-instruct-q4.gguf",
        "Phi-3 Mini 4K — excellent quality, small size (~2.2GB). RECOMMENDED."
    ),
    "phi3_5": (
        "bartowski/Phi-3.5-mini-instruct-GGUF",
        "Phi-3.5-mini-instruct-Q4_K_M.gguf",
        "Phi-3.5 Mini — slightly newer Phi, good reasoning (~2.2GB)."
    ),
    "mistral": (
        "TheBloke/Mistral-7B-Instruct-v0.2-GGUF",
        "mistral-7b-instruct-v0.2.Q4_K_M.gguf",
        "Mistral 7B Instruct — strong reasoning, 4GB RAM needed."
    ),
    "qwen": (
        "Qwen/Qwen2.5-3B-Instruct-GGUF",
        "qwen2.5-3b-instruct-q4_k_m.gguf",
        "Qwen 2.5 3B — multilingual, strong at structured output (~2GB)."
    ),
    "qwen7b": (
        "Qwen/Qwen2.5-7B-Instruct-GGUF",
        "qwen2.5-7b-instruct-q4_k_m.gguf",
        "Qwen 2.5 7B — better quality, needs ~4GB RAM."
    ),
    "gemma2": (
        "bartowski/gemma-2-2b-it-GGUF",
        "gemma-2-2b-it-Q4_K_M.gguf",
        "Gemma 2 2B — Google model, fast and capable (~1.5GB)."
    ),
    "llama3": (
        "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF",
        "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
        "Llama 3.1 8B — top quality, needs ~5GB RAM."
    ),
}


def list_models():
    print("\n📦 Available Models:\n")
    for key, (repo, filename, desc) in MODELS.items():
        print(f"  {key:<12} — {desc}")
        print(f"              Repo: {repo}")
        print(f"              File: {filename}\n")


def download(model_key: str, output_dir: str = "./models"):
    if model_key not in MODELS:
        print(f"❌ Unknown model: {model_key}")
        print(f"   Available: {', '.join(MODELS.keys())}")
        sys.exit(1)

    repo_id, filename, desc = MODELS[model_key]
    output_path = Path(output_dir) / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if output_path.exists():
        size_mb = output_path.stat().st_size / (1024 * 1024)
        print(f"✅ Model already downloaded: {output_path} ({size_mb:.0f} MB)")
        print(f"   Set GGUF_MODEL_PATH={output_path} or update .env")
        return str(output_path)

    print(f"\n🔽 Downloading: {desc}")
    print(f"   Repo  : {repo_id}")
    print(f"   File  : {filename}")
    print(f"   Output: {output_path}\n")

    try:
        from huggingface_hub import hf_hub_download

        local_path = hf_hub_download(
            repo_id=repo_id,
            filename=filename,
            local_dir=output_dir,
            local_dir_use_symlinks=False
        )

        size_mb = Path(local_path).stat().st_size / (1024 * 1024)
        print(f"\n✅ Downloaded successfully: {local_path} ({size_mb:.0f} MB)")
        print(f"\n👉 Next step: Set environment variable:")
        print(f"   export GGUF_MODEL_PATH={local_path}")
        print(f"   Or update your .env file: GGUF_MODEL_PATH={local_path}")
        return local_path

    except Exception as e:
        print(f"\n❌ Download failed: {e}")
        print("\nTroubleshooting:")
        print("  1. Check your internet connection")
        print("  2. Try: pip install huggingface-hub")
        print("  3. For private models: huggingface-cli login")
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Download a GGUF model for the Chart Recommendation System"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Model key (tinyllama, phi3, mistral, qwen, gemma2, llama3, ...)"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all available models"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="./models",
        help="Directory to save the model (default: ./models)"
    )

    args = parser.parse_args()

    if args.list:
        list_models()
        sys.exit(0)

    if args.model is None:
        print("No model specified. Use --list to see options.")
        print("Recommended for first-time use: --model phi3")
        parser.print_help()
        sys.exit(1)

    download(args.model, args.output_dir)
