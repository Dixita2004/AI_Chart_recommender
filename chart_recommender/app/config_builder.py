"""
config_builder.py
Converts the LLM's chart recommendation into a proper Superset ChartConfig
with params stringified as required by the Superset API.
"""

import json
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


def build_chart_config(
    chart_data: Dict[str, Any],
    dataset_id: int,
    reason: str,
    column_name: str
) -> Dict:
    """
    Takes a single chart dict from LLM output and returns a ChartConfig dict
    with params JSON-stringified in Superset's expected format.

    Superset expects params as a JSON string like:
        "{\"viz_type\": \"big_number_total\", \"datasource\": \"47__table\", ...}"
    """

    viz_type = chart_data.get("viz_type", "table")
    slice_name = chart_data.get("slice_name", f"Chart - {column_name}")
    datasource = f"{dataset_id}__table"
    raw_params = chart_data.get("params", {})

    # Always inject these mandatory fields into params
    raw_params["viz_type"] = viz_type
    raw_params["datasource"] = datasource

    # Ensure time column is correct everywhere it appears
    _fix_time_column(raw_params)

    # Ensure metric structure is valid if present
    _normalise_metrics(raw_params, column_name, viz_type)

    # Stringify params as Superset expects
    params_str = json.dumps(raw_params, ensure_ascii=False)

    return {
        "slice_name": slice_name,
        "viz_type": viz_type,
        "datasource": datasource,
        "params": params_str,
        "column_name": column_name,
        "reason": reason
    }


def _fix_time_column(params: dict):
    """
    Superset uses 'createdate_dt' (a calculated column) as the temporal axis.
    Never use raw 'createdate'. Fix it wherever it appears.
    """
    fields_to_check = ["granularity_sqla", "time_grain_sqla", "x_axis"]
    for field in fields_to_check:
        if params.get(field) == "createdate":
            params[field] = "createdate_dt"

    # Fix inside groupby lists
    if "groupby" in params and isinstance(params["groupby"], list):
        params["groupby"] = [
            "createdate_dt" if v == "createdate" else v
            for v in params["groupby"]
        ]


def _normalise_metrics(params: dict, column_name: str, viz_type: str):
    """
    Ensure metrics are in the correct Superset format.
    Superset accepts either:
      - Simple string: "count"
      - Object: {"expressionType": "SIMPLE", "column": {...}, "aggregate": "SUM", "label": "..."}
    """

    # If the LLM gave us a metric as a string, try to convert to object form
    metric = params.get("metric")
    if isinstance(metric, str):
        if metric.lower() == "count":
            params["metric"] = _count_metric()
        elif metric.lower() == "sum":
            params["metric"] = _simple_metric(column_name, "SUM")
        elif metric.lower() == "avg":
            params["metric"] = _simple_metric(column_name, "AVG")

    # Same for the metrics array
    metrics = params.get("metrics")
    if isinstance(metrics, list):
        normalised = []
        for m in metrics:
            if isinstance(m, str):
                if m.lower() == "count":
                    normalised.append(_count_metric())
                elif m.lower() in ("sum", "sum__" + column_name):
                    normalised.append(_simple_metric(column_name, "SUM"))
                elif m.lower() in ("avg", "avg__" + column_name):
                    normalised.append(_simple_metric(column_name, "AVG"))
                else:
                    normalised.append(m)
            else:
                normalised.append(m)
        params["metrics"] = normalised

    # For big_number_total with no metric, default to COUNT
    if viz_type == "big_number_total" and "metric" not in params:
        params["metric"] = _count_metric()

    # Add sensible defaults for time-series charts
    if viz_type in ("echarts_timeseries_bar", "echarts_timeseries_line", "echarts_timeseries_area"):
        if "granularity_sqla" not in params:
            params["granularity_sqla"] = "createdate_dt"
        if "time_grain_sqla" not in params:
            params["time_grain_sqla"] = "P1M"   # monthly granularity
        if not params.get("metrics"):
            params["metrics"] = [_count_metric()]

    # Pie/donut needs a metric
    if viz_type in ("pie", "donut") and "metric" not in params:
        params["metric"] = _count_metric()

    # echarts_bar groupby safety
    if viz_type == "echarts_bar":
        if not params.get("metrics"):
            params["metrics"] = [_count_metric()]


def _count_metric() -> dict:
    return {
        "expressionType": "SIMPLE",
        "column": None,
        "aggregate": "COUNT",
        "label": "COUNT(*)",
        "hasCustomLabel": False,
        "optionName": "metric_count"
    }


def _simple_metric(column_name: str, aggregate: str) -> dict:
    return {
        "expressionType": "SIMPLE",
        "column": {
            "column_name": column_name,
            "type": "REAL"
        },
        "aggregate": aggregate,
        "label": f"{aggregate}({column_name})",
        "hasCustomLabel": False,
        "optionName": f"metric_{aggregate.lower()}_{column_name}"
    }
