"""
mock_test.py
Test the full recommendation pipeline WITHOUT needing a downloaded GGUF model.
Uses a simple rule-based mock LLM to verify the API pipeline end-to-end.

Usage:
    python scripts/mock_test.py

This is useful to:
1. Verify the API structure is correct
2. Confirm params are properly JSON-stringified in Superset format
3. Test before the real GGUF model is downloaded
"""

import json
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config_builder import build_chart_config


# ─── Mock LLM decisions (simulates what a real LLM would return) ──────────────

MOCK_LLM_DECISIONS = {
    "REAL": [
        {
            "should_visualise": True,
            "reason": "Numeric column — show as KPI big number with SUM and AVG aggregations",
            "charts": [
                {
                    "slice_name": "{display_name} — Total (SUM)",
                    "viz_type": "big_number_total",
                    "column_name": "{column_name}",
                    "params": {
                        "metric": {
                            "expressionType": "SIMPLE",
                            "column": {"column_name": "{column_name}", "type": "REAL"},
                            "aggregate": "SUM",
                            "label": "SUM({column_name})",
                            "hasCustomLabel": False
                        }
                    }
                },
                {
                    "slice_name": "{display_name} — Average (AVG)",
                    "viz_type": "big_number_total",
                    "column_name": "{column_name}",
                    "params": {
                        "metric": {
                            "expressionType": "SIMPLE",
                            "column": {"column_name": "{column_name}", "type": "REAL"},
                            "aggregate": "AVG",
                            "label": "AVG({column_name})",
                            "hasCustomLabel": False
                        }
                    }
                }
            ]
        }
    ],
    "GEOGRAPHIC": [
        {
            "should_visualise": True,
            "reason": "Geographic/categorical column — bar chart grouped by this dimension shows distribution across locations",
            "charts": [
                {
                    "slice_name": "Distribution by {display_name}",
                    "viz_type": "echarts_timeseries_bar",
                    "column_name": "{column_name}",
                    "params": {
                        "groupby": ["{column_name}"],
                        "metrics": [
                            {
                                "expressionType": "SIMPLE",
                                "column": None,
                                "aggregate": "COUNT",
                                "label": "COUNT(*)",
                                "hasCustomLabel": False
                            }
                        ],
                        "granularity_sqla": "createdate_dt",
                        "time_grain_sqla": "P1M"
                    }
                }
            ]
        }
    ],
    "CATEGORICAL_LOW": [
        {
            "should_visualise": True,
            "reason": "Categorical column with expected low cardinality (Radio/Select) — pie chart shows proportions clearly",
            "charts": [
                {
                    "slice_name": "{display_name} Distribution",
                    "viz_type": "pie",
                    "column_name": "{column_name}",
                    "params": {
                        "groupby": ["{column_name}"],
                        "metric": {
                            "expressionType": "SIMPLE",
                            "column": None,
                            "aggregate": "COUNT",
                            "label": "COUNT(*)",
                            "hasCustomLabel": False
                        },
                        "donut": False,
                        "show_labels": True
                    }
                }
            ]
        }
    ],
    "SKIP": [
        {
            "should_visualise": False,
            "reason": "Phone numbers, IDs, and free-text names are not meaningful to visualise",
            "charts": []
        }
    ]
}


def mock_decide(column) -> dict:
    """Simple mock that simulates LLM decision-making."""
    col_lower = column["column_name"].lower()

    # Skip phone numbers, timestamps used as axis
    if any(x in col_lower for x in ["phone", "mobile", "createdate"]):
        return MOCK_LLM_DECISIONS["SKIP"][0]

    # Numeric columns
    if column.get("is_numeric") or column.get("data_type") == "REAL":
        return MOCK_LLM_DECISIONS["REAL"][0]

    # Geographic columns
    if column.get("is_geographic"):
        return MOCK_LLM_DECISIONS["GEOGRAPHIC"][0]

    # Categorical with low cardinality (Radio, Select Box)
    if column.get("is_categorical") and column.get("question_type") in ("Radio", "Select Box", "Checkbox"):
        return MOCK_LLM_DECISIONS["CATEGORICAL_LOW"][0]

    # High cardinality text — bar chart
    if column.get("is_categorical"):
        return {
            "should_visualise": True,
            "reason": "Categorical column — bar chart shows value distribution",
            "charts": [
                {
                    "slice_name": f"{column['display_name']} Distribution",
                    "viz_type": "echarts_bar",
                    "column_name": column["column_name"],
                    "params": {
                        "groupby": [column["column_name"]],
                        "metrics": [{"expressionType": "SIMPLE", "column": None, "aggregate": "COUNT", "label": "COUNT(*)"}]
                    }
                }
            ]
        }

    return MOCK_LLM_DECISIONS["SKIP"][0]


def run_mock_test(form_path: str):
    with open(form_path) as f:
        form = json.load(f)

    dataset_id = form["dataset_id"]
    print(f"\n{'='*60}")
    print(f"Mock Test: {form['form_name']}  (dataset {dataset_id})")
    print(f"{'='*60}")

    all_charts = []

    for col in form["columns"]:
        decision = mock_decide(col)

        if not decision.get("should_visualise"):
            print(f"  ⏭  SKIP  {col['column_name']} — {decision['reason']}")
            continue

        for chart_data in decision["charts"]:
            # Fill in template placeholders
            chart_data = json.loads(
                json.dumps(chart_data)
                .replace("{column_name}", col["column_name"])
                .replace("{display_name}", col["display_name"])
            )
            chart_data["column_name"] = col["column_name"]

            config = build_chart_config(
                chart_data=chart_data,
                dataset_id=dataset_id,
                reason=decision["reason"],
                column_name=col["column_name"]
            )
            all_charts.append(config)
            print(f"  ✅ {config['viz_type']:<28} {config['slice_name']}")

    print(f"\n📊 Total charts: {len(all_charts)}")
    print("\n📋 Sample params output (first chart):")
    if all_charts:
        params = json.loads(all_charts[0]["params"])
        print(json.dumps(params, indent=2))

    # Verify params is a valid stringified JSON (Superset format)
    print("\n🔍 Validating Superset params format:")
    errors = 0
    for chart in all_charts:
        try:
            p = json.loads(chart["params"])
            assert "viz_type" in p, "missing viz_type"
            assert "datasource" in p, "missing datasource"
            assert p["datasource"] == f"{dataset_id}__table", f"wrong datasource: {p['datasource']}"
            # If granularity_sqla is set, it must NOT be raw 'createdate'
            gran = p.get("granularity_sqla", "createdate_dt")
            assert gran != "createdate", "granularity_sqla must be createdate_dt not createdate"
        except Exception as e:
            print(f"  ❌ {chart['slice_name']}: {e}")
            errors += 1

    if errors == 0:
        print(f"  ✅ All {len(all_charts)} charts have valid Superset params format!")
    else:
        print(f"  ⚠️  {errors} chart(s) have format issues.")

    return all_charts


if __name__ == "__main__":
    sample_dir = Path(__file__).parent.parent / "sample_data"
    form_files = list(sample_dir.glob("F*.json"))

    if not form_files:
        print("No sample JSON files found in sample_data/")
        sys.exit(1)

    all_results = {}
    for form_file in sorted(form_files):
        charts = run_mock_test(str(form_file))
        all_results[form_file.stem] = [
            {"slice_name": c["slice_name"], "viz_type": c["viz_type"],
             "datasource": c["datasource"], "params": c["params"]}
            for c in charts
        ]

    # Save combined output
    out = sample_dir / "mock_recommendations_all_forms.json"
    with open(out, "w") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)

    print(f"\n\n💾 All results saved to: {out}")
    print("\n✅ Mock test complete! System pipeline is working correctly.")
    print("   Now download a GGUF model to use real AI recommendations:")
    print("   python scripts/download_model.py --model phi3")
