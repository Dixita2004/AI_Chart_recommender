"""
ChartRecommender — uses local GGUF model to decide which Superset chart
to create for each column. Pure AI decision-making, zero hardcoded rules.
"""

import json
import logging
import os
from typing import List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from app.main import FormMetadata, ColumnMeta, ChartConfig

logger = logging.getLogger(__name__)

# ─── Superset Chart Type Reference ────────────────────────────────────────────
# The AI uses this catalogue to choose from. viz_type = Superset internal name.

CHART_CATALOGUE = """
AVAILABLE SUPERSET CHART TYPES (use exact viz_type values):

BASIC:
- bar: Bar Chart (vertical/horizontal) — categorical comparisons
- echarts_bar: ECharts Bar Chart — better styling for categories
- line: Line Chart — trends, continuous data  
- area: Area Chart — cumulative or part-to-whole over time
- pie: Pie Chart — proportions, low-cardinality categories
- donut: Donut Chart — same as pie but with center space

TIME-SERIES:
- echarts_timeseries_line: Time-series Line — trends over time
- echarts_timeseries_bar: Time-series Bar — counts/sums over time
- echarts_timeseries_area: Time-series Area — volume over time
- echarts_timeseries_scatter: Time-series Scatter — distribution over time

NUMBERS / KPI:
- big_number_total: Big Number — single aggregated KPI (SUM, COUNT, AVG)
- big_number: Big Number with Trendline — KPI + mini trend chart

DISTRIBUTION:
- histogram: Histogram — numeric value distribution
- box_plot: Box Plot — statistical spread (median, quartiles)
- scatter: Scatter Plot — correlation between two numeric columns

COMPARISON / TABLE:
- table: Table — raw or aggregated tabular view
- pivot_table: Pivot Table — cross-tabulated summary
- compare: Compare Chart — period-over-period comparison

GEOGRAPHIC:
- world_map: World Map — country-level data
- country_map: Country Map — state/region within a country
- deck_scatter: Deck.gl Scatter Map — lat/lon point data
- deck_grid: Deck.gl Grid Map — density grid

HIERARCHICAL:
- treemap: Treemap — hierarchical proportions
- sunburst: Sunburst — nested hierarchy

ADVANCED:
- funnel: Funnel Chart — sequential stage drop-off
- gauge: Gauge Chart — single metric vs target
- radar: Radar Chart — multi-axis comparison
- heatmap: Heatmap — two-dimensional frequency/value
- calendar_heatmap: Calendar Heatmap — daily metric over a year
- word_cloud: Word Cloud — text frequency
- sankey: Sankey Diagram — flow between categories
- waterfall: Waterfall Chart — incremental changes to a value

IMPORTANT RULES:
- NEVER use "dist_bar" — it is NOT supported
- For time-series, always use "createdate_dt" as the x-axis column
- For geographic grouping, use echarts_timeseries_bar or echarts_bar with groupby
- big_number_total is ideal for numeric totals/KPIs
- pie is only good for columns with ≤ 10 unique values expected
"""


class ChartRecommender:
    """
    Loads a local GGUF model and uses it to recommend Superset chart configs.
    """

    def __init__(self):
        self.llm = None
        self.is_loaded = False
        self.model_name = "not loaded"

        # Model path — set via env var or default
        self.model_path = os.environ.get(
            "GGUF_MODEL_PATH",
            "./models/model.gguf"
        )

    def load_model(self):
        """Load the GGUF model using llama-cpp-python."""
        try:
            from llama_cpp import Llama

            if not os.path.exists(self.model_path):
                raise FileNotFoundError(
                    f"Model not found at: {self.model_path}\n"
                    f"Run: python scripts/download_model.py"
                )

            logger.info(f"Loading model from: {self.model_path}")
            self.llm = Llama(
                model_path=self.model_path,
                n_ctx=4096,          # context window
                n_threads=4,         # CPU threads
                n_gpu_layers=0,      # set > 0 if you have GPU
                verbose=False
            )
            self.model_name = os.path.basename(self.model_path)
            self.is_loaded = True
            logger.info(f"Model loaded: {self.model_name}")

        except ImportError:
            raise RuntimeError(
                "llama-cpp-python not installed. Run: pip install llama-cpp-python"
            )
        except Exception as e:
            raise RuntimeError(f"Failed to load model: {e}")

    def _call_llm(self, prompt: str, max_tokens: int = 1024) -> str:
        """Send a prompt to the local LLM and return the text response."""
        if self.llm is None:
            raise RuntimeError("Model not loaded")

        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            temperature=0.1,      # low temp = deterministic/focused
            top_p=0.9,
            stop=["</json>", "###", "\n\n\n"],
            echo=False
        )
        return response["choices"][0]["text"].strip()

    def _build_prompt(self, form_metadata, column: "ColumnMeta") -> str:
        """Build a structured prompt for a single column."""

        # Summarise form context
        form_context = (
            f"Form Name: {form_metadata.form_name}\n"
            f"Form ID: {form_metadata.form_id}\n"
            f"Dataset ID: {form_metadata.dataset_id}\n"
            f"Dataset Name: {form_metadata.dataset_name}\n"
            f"Total Rows: {form_metadata.total_rows}\n"
            f"Has Data: {form_metadata.data_available}\n"
            f"Temporal Column (for time axis): {form_metadata.temporal_column}\n"
        )

        # Summarise the column being analysed
        col_context = (
            f"Column: {column.column_name}\n"
            f"Display Name: {column.display_name}\n"
            f"Data Type: {column.data_type}\n"
            f"Is Temporal: {column.is_temporal}\n"
            f"Is Numeric: {column.is_numeric}\n"
            f"Is Categorical: {column.is_categorical}\n"
            f"Is Geographic: {column.is_geographic}\n"
            f"Question Type: {column.question_type or 'N/A'}\n"
            f"Question Name: {column.question_name or 'N/A'}\n"
        )

        # Sample data snippet if available
        sample_values = []
        if form_metadata.row_sample:
            for row in form_metadata.row_sample[:5]:
                val = row.get(column.column_name)
                if val is not None:
                    sample_values.append(str(val))

        sample_text = (
            f"Sample values: {', '.join(sample_values)}"
            if sample_values
            else "No sample data available (schema-only mode)."
        )

        datasource = f"{form_metadata.dataset_id}__table"

        prompt = f"""You are an expert data visualization engineer for Apache Superset.
Your task: Decide the BEST chart for ONE column from a survey form dataset.

{CHART_CATALOGUE}

=== FORM CONTEXT ===
{form_context}

=== COLUMN TO ANALYSE ===
{col_context}
{sample_text}

=== YOUR TASK ===
1. Decide if this column is WORTH visualising (skip IDs, phone numbers, free-text names).
2. If worth visualising, choose the BEST viz_type from the catalogue above.
3. Build a complete Superset chart params JSON.
4. For NUMERIC columns: create TWO charts — one with SUM metric, one with AVG metric.
5. For the TIME axis always use: "{form_metadata.temporal_column}" (NOT "createdate").
6. datasource format is always: "{datasource}"

Respond ONLY with a valid JSON array. Each item must have:
{{
  "should_visualise": true/false,
  "reason": "one sentence explanation",
  "charts": [
    {{
      "slice_name": "Human readable chart title",
      "viz_type": "exact_viz_type_string",
      "column_name": "{column.column_name}",
      "params": {{ /* full Superset params object — will be JSON.stringify'd */ }}
    }}
  ]
}}

If should_visualise is false, set charts to [].

PARAMS RULES per chart type:
- big_number_total: include metric with expressionType SIMPLE, column, aggregate (SUM or AVG), datasource, viz_type, slice_name
- echarts_timeseries_bar / echarts_bar: include groupby array, metrics array, viz_type, datasource
- pie / donut: include groupby, metric, viz_type, datasource
- echarts_timeseries_line: include metrics, groupby or x_axis set to temporal_column
- table: include columns array, metrics array
- histogram: include column, bins
- scatter: include entity, x, y columns
- heatmap: include all_columns_x, all_columns_y, metric

Start your JSON response immediately. No preamble.
"""
        return prompt

    def _parse_llm_response(self, raw: str, column_name: str) -> dict:
        """Extract JSON from LLM response robustly."""
        # Try to find JSON array in the response
        raw = raw.strip()

        # Find first '[' and last ']'
        start = raw.find('{')
        end = raw.rfind('}') + 1

        if start == -1 or end == 0:
            logger.warning(f"No JSON found for column {column_name}")
            return {"should_visualise": False, "reason": "LLM returned no JSON", "charts": []}

        json_str = raw[start:end]

        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            # Try to fix common LLM JSON mistakes
            import re
            # Remove trailing commas before } or ]
            json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
            try:
                return json.loads(json_str)
            except Exception:
                logger.warning(f"Failed to parse JSON for {column_name}: {raw[:200]}")
                return {"should_visualise": False, "reason": "JSON parse failed", "charts": []}

    def recommend(self, form_metadata) -> List:
        """
        Main entry point: iterate over all columns, call LLM per column,
        return list of ChartConfig objects.
        """
        from app.config_builder import build_chart_config

        all_charts = []

        # Skip columns that are almost never worth visualising
        SKIP_PATTERNS = {
            "createdate",     # handled as temporal axis, not visualised alone
            "phone",
            "mobile",
        }

        for column in form_metadata.columns:
            # Skip internal/utility columns by pattern
            col_lower = column.column_name.lower()
            if any(skip in col_lower for skip in SKIP_PATTERNS):
                logger.info(f"Skipping column (pattern match): {column.column_name}")
                continue

            logger.info(f"Asking LLM about column: {column.column_name}")

            try:
                prompt = self._build_prompt(form_metadata, column)
                raw_response = self._call_llm(prompt, max_tokens=800)
                logger.debug(f"LLM raw response: {raw_response[:300]}")

                parsed = self._parse_llm_response(raw_response, column.column_name)

                if not parsed.get("should_visualise", False):
                    logger.info(f"  → LLM decided: skip. Reason: {parsed.get('reason', '')}")
                    continue

                charts_data = parsed.get("charts", [])
                logger.info(f"  → LLM recommended {len(charts_data)} chart(s)")

                for chart_data in charts_data:
                    try:
                        config = build_chart_config(
                            chart_data=chart_data,
                            dataset_id=form_metadata.dataset_id,
                            reason=parsed.get("reason", "AI recommended"),
                            column_name=column.column_name
                        )
                        all_charts.append(config)
                    except Exception as e:
                        logger.error(f"  Config build error for {column.column_name}: {e}")

            except Exception as e:
                logger.error(f"LLM error for column {column.column_name}: {e}")
                continue

        logger.info(f"Total charts recommended: {len(all_charts)}")
        return all_charts
