"""
test_api.py
Test the chart recommendation API by sending one of the sample form JSONs.

Usage:
    python scripts/test_api.py --form sample_data/F0000080_sample.json
    python scripts/test_api.py --form sample_data/F0000080_sample.json --url http://localhost:8000
"""

import argparse
import json
import sys
import requests
from pathlib import Path


def test_recommend(form_path: str, base_url: str = "http://localhost:8000"):
    form_path = Path(form_path)
    if not form_path.exists():
        print(f"❌ File not found: {form_path}")
        sys.exit(1)

    with open(form_path) as f:
        payload = json.load(f)

    print(f"\n📤 Sending: {form_path.name}")
    print(f"   Form: {payload.get('form_name')}")
    print(f"   Columns: {len(payload.get('columns', []))}")
    print(f"   Endpoint: {base_url}/recommend\n")

    try:
        resp = requests.post(
            f"{base_url}/recommend",
            json=payload,
            timeout=300   # LLM can be slow on CPU
        )
        resp.raise_for_status()
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API. Is the server running?")
        print("   Start it with: python run.py")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"❌ HTTP Error: {e}")
        print(f"   Response: {resp.text}")
        sys.exit(1)

    data = resp.json()

    print("=" * 60)
    print(f"✅ Recommendations for: {data['form_name']}")
    print(f"   Total charts: {data['total_charts']}")
    print(f"   Model used: {data['model_used']}")
    print("=" * 60)

    for i, chart in enumerate(data["charts"], 1):
        params = json.loads(chart["params"])
        print(f"\n[{i}] {chart['slice_name']}")
        print(f"    viz_type  : {chart['viz_type']}")
        print(f"    column    : {chart['column_name']}")
        print(f"    datasource: {chart['datasource']}")
        print(f"    reason    : {chart['reason']}")
        print(f"    params    : {json.dumps(params, indent=6)[:400]}...")

    # Save output
    out_file = Path("sample_data") / f"{form_path.stem}_recommendations.json"
    with open(out_file, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"\n💾 Saved full output to: {out_file}")


def test_health(base_url: str = "http://localhost:8000"):
    try:
        resp = requests.get(f"{base_url}/health", timeout=10)
        data = resp.json()
        print(f"\n🏥 Health check:")
        print(f"   Status      : {data['status']}")
        print(f"   Model loaded: {data['model_loaded']}")
        print(f"   Model name  : {data['model_name']}")
    except Exception as e:
        print(f"❌ Health check failed: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--form", type=str, default="sample_data/F0000080_sample.json")
    parser.add_argument("--url", type=str, default="http://localhost:8000")
    parser.add_argument("--health", action="store_true", help="Only check health")
    args = parser.parse_args()

    if args.health:
        test_health(args.url)
    else:
        test_health(args.url)
        test_recommend(args.form, args.url)
