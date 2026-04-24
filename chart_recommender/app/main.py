"""
AI-Based Chart Recommendation System for Apache Superset
Uses local GGUF model via llama-cpp-python — NO OpenAI, NO paid APIs
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Any, Dict
import json
import logging

from app.recommender import ChartRecommender

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Chart Recommendation System",
    description="Recommends Superset chart configurations using local GGUF LLM",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global recommender instance (model loaded once at startup)
recommender: Optional[ChartRecommender] = None


@app.on_event("startup")
async def startup_event():
    global recommender
    logger.info("Loading GGUF model...")
    recommender = ChartRecommender()
    recommender.load_model()
    logger.info("Model loaded successfully.")


# ─── Request / Response Schemas ───────────────────────────────────────────────

class ColumnMeta(BaseModel):
    column_name: str
    display_name: str
    data_type: str                  # TEXT, REAL, TIMESTAMP, INTEGER
    is_temporal: bool = False
    is_numeric: bool = False
    is_categorical: bool = False
    is_geographic: bool = False
    question_name: Optional[str] = None
    question_type: Optional[str] = None
    chart_note: Optional[str] = None


class DateRange(BaseModel):
    earliest: str = ""
    latest: str = ""


class FormMetadata(BaseModel):
    dataset_id: int
    dataset_name: str
    form_id: str
    form_name: str
    total_rows: int = 0
    data_available: bool = False
    date_range: DateRange = DateRange()
    temporal_column: str = "createdate_dt"
    columns: List[ColumnMeta]
    row_sample: List[Dict[str, Any]] = []
    ai_instruction: Optional[str] = None


class ChartConfig(BaseModel):
    slice_name: str
    viz_type: str
    datasource: str
    params: str           # JSON-stringified params (Superset format)
    column_name: str
    reason: str           # Why AI chose this chart


class RecommendationResponse(BaseModel):
    form_id: str
    form_name: str
    dataset_id: int
    total_charts: int
    charts: List[ChartConfig]
    model_used: str


# ─── Endpoints ────────────────────────────────────────────────────────────────

@app.post("/recommend", response_model=RecommendationResponse)
async def recommend_charts(metadata: FormMetadata):
    """
    Main endpoint. Send form schema metadata, get back Superset chart configs.
    """
    if recommender is None:
        raise HTTPException(status_code=503, detail="Model not loaded yet")

    try:
        charts = recommender.recommend(metadata)
        return RecommendationResponse(
            form_id=metadata.form_id,
            form_name=metadata.form_name,
            dataset_id=metadata.dataset_id,
            total_charts=len(charts),
            charts=charts,
            model_used=recommender.model_name
        )
    except Exception as e:
        logger.error(f"Recommendation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "model_loaded": recommender is not None and recommender.is_loaded,
        "model_name": recommender.model_name if recommender else None
    }


@app.get("/")
async def root():
    return {"message": "AI Chart Recommendation API is running. POST to /recommend"}
