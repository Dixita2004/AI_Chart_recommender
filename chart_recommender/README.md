# 📊 AI Chart Recommendation System for Apache Superset

An AI-powered REST API that takes form schema metadata and recommends the best
Superset chart configurations — using a **local GGUF model** (no OpenAI, no paid APIs).

---

## 🏗️ Architecture

```
[Sir's Backend]
     │
     │  POST /recommend  (form schema JSON)
     ▼
[This FastAPI Server]
     │
     │  Prompt per column
     ▼
[Local GGUF Model via llama-cpp-python]
   (Phi-3 / Mistral / Qwen / TinyLlama)
     │
     │  JSON chart decisions
     ▼
[Config Builder]  →  Superset-format params (JSON-stringified)
     │
     ▼
[Response JSON]  →  Sir uses to create charts in Superset
```

---

## ⚡ Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

> **Note on llama-cpp-python**: It compiles C++ during install. Takes 2-5 minutes.
> If it fails, see Troubleshooting section below.

### 2. Download a model
```bash
# See all available models
python scripts/download_model.py --list

# Download Phi-3 Mini (RECOMMENDED — best quality/speed balance, ~2.2GB)
python scripts/download_model.py --model phi3

# Or TinyLlama for quick testing (~700MB, less accurate)
python scripts/download_model.py --model tinyllama

# Or Mistral 7B for best quality (~4GB RAM needed)
python scripts/download_model.py --model mistral
```

### 3. Configure
```bash
cp .env.example .env
# Edit .env and set GGUF_MODEL_PATH to the downloaded model file
```

### 4. Start the server
```bash
python run.py
```

Server starts at: **http://localhost:8000**
API docs at: **http://localhost:8000/docs**

### 5. Test it
```bash
python scripts/test_api.py --form sample_data/F0000080_sample.json
```

---

## 📡 API Reference

### `POST /recommend`

**Request body** — the form metadata JSON (same format Sir sends):

```json
{
  "dataset_id": 44,
  "dataset_name": "form_f0000080",
  "form_id": "F0000080",
  "form_name": "Formation of Village Institution",
  "total_rows": 0,
  "data_available": false,
  "date_range": { "earliest": "", "latest": "" },
  "temporal_column": "createdate_dt",
  "columns": [
    {
      "column_name": "q0000120_total_no_of_members_male",
      "display_name": "Total No Of Members Male",
      "data_type": "REAL",
      "is_temporal": false,
      "is_numeric": true,
      "is_categorical": false,
      "is_geographic": false,
      "question_name": "Total no. of members male",
      "question_type": "Number"
    }
    // ... more columns
  ],
  "row_sample": []
}
```

**Response** — list of Superset chart configurations:

```json
{
  "form_id": "F0000080",
  "form_name": "Formation of Village Institution",
  "dataset_id": 44,
  "total_charts": 5,
  "model_used": "Phi-3-mini-4k-instruct-q4.gguf",
  "charts": [
    {
      "slice_name": "Total Male Members (SUM)",
      "viz_type": "big_number_total",
      "datasource": "44__table",
      "column_name": "q0000120_total_no_of_members_male",
      "reason": "Numeric KPI — best shown as a big number total",
      "params": "{\"viz_type\": \"big_number_total\", \"datasource\": \"44__table\", \"metric\": {\"expressionType\": \"SIMPLE\", \"column\": {\"column_name\": \"q0000120_total_no_of_members_male\", \"type\": \"REAL\"}, \"aggregate\": \"SUM\", \"label\": \"SUM(q0000120_total_no_of_members_male)\"}}"
    }
  ]
}
```

### `GET /health`
```json
{
  "status": "ok",
  "model_loaded": true,
  "model_name": "Phi-3-mini-4k-instruct-q4.gguf"
}
```

---

## 🤖 Supported Models

| Key         | Model                    | Size   | RAM Needed | Notes                     |
|-------------|--------------------------|--------|------------|---------------------------|
| `tinyllama` | TinyLlama 1.1B           | ~700MB | ~1GB       | Fastest, basic quality    |
| `phi3`      | Phi-3 Mini 4K            | ~2.2GB | ~3GB       | ⭐ **RECOMMENDED**        |
| `phi3_5`    | Phi-3.5 Mini             | ~2.2GB | ~3GB       | Slightly newer Phi        |
| `gemma2`    | Gemma 2 2B               | ~1.5GB | ~2GB       | Good structured output    |
| `qwen`      | Qwen 2.5 3B              | ~2GB   | ~3GB       | Strong at JSON output     |
| `qwen7b`    | Qwen 2.5 7B              | ~4GB   | ~6GB       | Better reasoning          |
| `mistral`   | Mistral 7B Instruct v0.2 | ~4GB   | ~6GB       | Excellent general quality |
| `llama3`    | Llama 3.1 8B             | ~5GB   | ~7GB       | Top quality               |

All models are **Q4_K_M quantized** GGUF format for optimal CPU performance.

---

## 📊 Supported Chart Types (AI Chooses From)

The AI selects the most meaningful chart from the full Superset catalogue:

- **Big Number / KPI**: `big_number_total`, `big_number`
- **Bar Charts**: `echarts_bar`, `echarts_timeseries_bar`
- **Line Charts**: `echarts_timeseries_line`, `line`
- **Pie/Donut**: `pie`, `donut`
- **Area**: `echarts_timeseries_area`, `area`
- **Scatter**: `scatter`, `echarts_timeseries_scatter`
- **Distribution**: `histogram`, `box_plot`
- **Tables**: `table`, `pivot_table`
- **Geographic**: `world_map`, `country_map`, `deck_scatter`
- **Hierarchical**: `treemap`, `sunburst`
- **Advanced**: `heatmap`, `funnel`, `gauge`, `radar`, `sankey`, `waterfall`

> ❌ `dist_bar` is intentionally excluded (not supported by current Superset)

---

## ⚙️ Configuration

Edit `.env` to tune:

```env
GGUF_MODEL_PATH=./models/Phi-3-mini-4k-instruct-q4.gguf
LLM_N_THREADS=4          # set to your CPU core count
LLM_N_GPU_LAYERS=0       # set > 0 for GPU acceleration (CUDA/Metal)
LLM_N_CTX=4096           # context window
LLM_TEMPERATURE=0.1      # lower = more consistent outputs
```

---

## 🔧 Troubleshooting

### llama-cpp-python install fails
```bash
# Install build tools first (Linux)
sudo apt-get install -y cmake build-essential

# Then install
pip install llama-cpp-python

# For GPU support (CUDA):
CMAKE_ARGS="-DLLAMA_CUBLAS=on" pip install llama-cpp-python

# For Mac (Metal/Apple Silicon):
CMAKE_ARGS="-DLLAMA_METAL=on" pip install llama-cpp-python
```

### Server starts but model loads slowly
- Normal for first load — model is read from disk into RAM
- Phi-3 typically loads in 15-30 seconds on CPU

### LLM gives inconsistent JSON
- Try a larger model (phi3 > tinyllama)
- Lower temperature in `.env`: `LLM_TEMPERATURE=0.05`

### Out of memory
- Use a smaller model (tinyllama, gemma2)
- Reduce `LLM_N_CTX` in `.env` to 2048

---

## 📁 Project Structure

```
chart_recommender/
├── app/
│   ├── main.py           # FastAPI app, endpoints
│   ├── recommender.py    # LLM loading & prompting logic
│   └── config_builder.py # Convert LLM output → Superset params
├── scripts/
│   ├── download_model.py # Download GGUF models from HuggingFace
│   └── test_api.py       # Test the API with sample data
├── models/               # GGUF model files go here (git-ignored)
├── sample_data/          # Sample form metadata JSONs
├── run.py                # Server startup script
├── requirements.txt
├── .env.example
└── README.md
```
