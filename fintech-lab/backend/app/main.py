import json
import logging
import os
from typing import Any, Dict, Optional
import joblib
import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

# Directory where the notebook saved the model + metadata.

MODEL_DIR = os.getenv("MODEL_DIR", "/app/models")
# Default ticker used by the notebook (students can change via env).

DEFAULT_TICKER = os.getenv("DEFAULT_TICKER", "AAPL").lower()

# Ollama configuration (inside docker network).
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fin-time-backend")

# Global model + metadata objects
MODEL = None
MODEL_META: Dict[str, Any] = {}
MODEL_FEATURES = ["log_ret", "ma_5", "ma_20"]
# ---------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------


class PredictRequest(BaseModel):
    """Input features for prediction."""
    log_ret: float = Field(..., description="Today's log return")
    ma_5: float = Field(..., description="5-day moving average price")
    ma_20: float = Field(..., description="20-day moving average price")
    ticker: Optional[str] = Field(
        None,
        description="Ticker symbol. If omitted, use the default model ticker.",
    )

class PredictResponse(BaseModel):
    """Model prediction result."""
    ticker: str
    prediction: float
    features: Dict[str, float]

class ExplainRequest(BaseModel):
    """Request for LLM explanation of a prediction."""
    log_ret: float = Field(..., description="Today's log return")
    ma_5: float = Field(..., description="5-day moving average price")
    ma_20: float = Field(..., description="20-day moving average price")
    prediction: float = Field(..., description="Predicted next-day log return")
    ticker: Optional[str] = Field(
        None, description="Ticker symbol, for context in the explanation."
    )
    user_note: Optional[str] = Field(
        None,
        description="Optional extra context or question from the user.",
    )

class ExplainResponse(BaseModel):
    """Natural-language explanation from the LLM."""
    ticker: Optional[str]
    explanation: str

class PredictAndExplainRequest(BaseModel):
    """Single call that does prediction and explanation together."""
    log_ret: float
    ma_5: float
    ma_20: float
    ticker: Optional[str] = None
    user_note: Optional[str] = None

class PredictAndExplainResponse(BaseModel):
    """Combined output."""
    ticker: str
    prediction: float
    explanation: str
    features: Dict[str, float]

class ModelInfoResponse(BaseModel):
    """Metadata about the currently loaded model."""
    ticker: str
    features: Dict[str, Any]
    metrics: Dict[str, Any]
    meta_raw: Dict[str, Any]

# ---------------------------------------------------------------------
# Model Loading Helpers
# ---------------------------------------------------------------------

def _model_file_for_ticker(ticker: str) -> str:
    return os.path.join(MODEL_DIR, f"{ticker.lower()}_rf_next_ret.joblib")

def _meta_file_for_ticker(ticker: str) -> str:
    return os.path.join(MODEL_DIR, f"{ticker.lower()}_rf_next_ret_meta.json")

def load_model_and_meta(ticker: str) -> None:
    """
    Load model + metadata for the given ticker into globals.
    Raises HTTPException if files are missing.
    """
    global MODEL, MODEL_META, MODEL_FEATURES
    ticker = ticker.lower()
    model_path = _model_file_for_ticker(ticker)
    meta_path = _meta_file_for_ticker(ticker)

    if not os.path.exists(model_path):
        msg = f"Model file not found for ticker '{ticker}': {model_path}"
        logger.error(msg)
        raise HTTPException(status_code=500, detail=msg)

    if not os.path.exists(meta_path):
        msg = f"Metadata file not found for ticker '{ticker}': {meta_path}"
        logger.error(msg)
        raise HTTPException(status_code=500, detail=msg)

    logger.info("Loading model from %s", model_path)
    MODEL = joblib.load(model_path)
    logger.info("Loading metadata from %s", meta_path)
    with open(meta_path, "r") as f:
        MODEL_META = json.load(f)
    # Use features from metadata if present; otherwise default to notebook list.
    MODEL_FEATURES = MODEL_META.get("features", ["log_ret", "ma_5", "ma_20"])
    logger.info("Model loaded for ticker '%s' with features: %s",
                ticker, MODEL_FEATURES)

# ---------------------------------------------------------------------
# Ollama Helper
# ---------------------------------------------------------------------

def call_ollama_chat(prompt: str) -> str:
    """
    Call Ollama's /api/chat endpoint with a simple system + user message.
    Returns the 'content' string.
    Assumes Ollama is reachable at OLLAMA_BASE_URL (e.g. http://ollama:11434).
    """
    url = f"{OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system",
             "content": "You are a careful financial educator. "
                        "Explain clearly and avoid giving direct investment advice."},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
    }

    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        # Ollama's chat API typically returns: {"message": {"role": "...", "content": "..."}}
        message = data.get("message", {})
        content = message.get("content", "").strip()
        if not content:
            raise RuntimeError("Empty content from Ollama")
        return content
    except Exception as exc:
        logger.exception("Error while calling Ollama: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="LLM explanation service is temporarily unavailable.",
        )

# ---------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------

app = FastAPI(
    title="Financial Time Series Lab API",
    description=(
        "Backend for Lecture 2 Lab.\n\n"
        "Loads a RandomForest model trained in JupyterLab (lecture2_lab.ipynb), "
        "predicts next-day log return, and uses an LLM via Ollama to explain the prediction."
    ),
    version="1.0.0",
)

@app.on_event("startup")
def startup_event() -> None:
    """
    Load the default model at startup so we fail early if files are missing.
    """
    logger.info("Starting Financial Time Series Lab API")
    logger.info("Model directory: %s", MODEL_DIR)
    logger.info("Default ticker : %s", DEFAULT_TICKER)
    load_model_and_meta(DEFAULT_TICKER)

# ---------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------

@app.get("/health")
def health() -> Dict[str, Any]:
    """
    Simple health check.
    Returns:
        - status: "ok" or "error"
        - model_loaded: bool
        - ticker: from metadata (if loaded)
        - features: model feature names
    """
    status = "ok" if MODEL is not None else "error"
    ticker = MODEL_META.get("ticker", DEFAULT_TICKER) if MODEL_META else DEFAULT_TICKER
    return {
        "status": status,
        "model_loaded": MODEL is not None,
        "ticker": ticker,
        "features": MODEL_FEATURES,
    }

@app.get("/model-info", response_model=ModelInfoResponse)
def model_info() -> ModelInfoResponse:
    """
    Return basic information about the currently loaded model.
    """
    if MODEL is None or not MODEL_META:
        raise HTTPException(status_code=500, detail="Model not loaded.")

    ticker = MODEL_META.get("ticker", DEFAULT_TICKER)
    features_info = {
        "names": MODEL_FEATURES,
    }
    metrics_info = {
        "r2_test": MODEL_META.get("r2_test"),
        "rmse_test": MODEL_META.get("rmse_test"),
        "train_start": MODEL_META.get("train_start"),
        "train_end": MODEL_META.get("train_end"),
        "test_start": MODEL_META.get("test_start"),
        "test_end": MODEL_META.get("test_end"),
    }

    return ModelInfoResponse(
        ticker=ticker,
        features=features_info,
        metrics=metrics_info,
        meta_raw=MODEL_META,
    )

@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest) -> PredictResponse:
    """
    Predict next-day log return given today's features (log_ret, ma_5, ma_20).
    The ticker field is optional in this lab version.
    If provided and different from the current model's ticker, we will attempt
    to reload model + metadata for that ticker.
    """
    global MODEL

    if MODEL is None:
        raise HTTPException(status_code=500, detail="Model not loaded.")
    requested_ticker = (req.ticker or MODEL_META.get("ticker") or DEFAULT_TICKER).lower()

    current_ticker = MODEL_META.get("ticker", DEFAULT_TICKER).lower()
    # If the user asks for a different ticker, try loading its model.
    if requested_ticker != current_ticker:
        logger.info("Reloading model for ticker '%s' (current: '%s')",
                    requested_ticker, current_ticker)
        load_model_and_meta(requested_ticker)

    # Build feature vector in the order expected by the model.
    feature_values = {
        "log_ret": req.log_ret,
        "ma_5": req.ma_5,
        "ma_20": req.ma_20,
    }

    X = [[feature_values[name] for name in MODEL_FEATURES]]
    try:
        pred = float(MODEL.predict(X)[0])
    except Exception as exc:
        logger.exception("Error during model prediction: %s", exc)
        raise HTTPException(status_code=500, detail="Error during model prediction.")

    return PredictResponse(
        ticker=MODEL_META.get("ticker", requested_ticker),
        prediction=pred,
        features=feature_values,
    )

@app.post("/explain", response_model=ExplainResponse)
def explain(req: ExplainRequest) -> ExplainResponse:
    """
    Ask the LLM (via Ollama) to explain a prediction in simple terms.
    The client must supply the numeric prediction value (from /predict).
    """
    ticker = (req.ticker or MODEL_META.get("ticker") or DEFAULT_TICKER).upper()
    user_note_text = f"\nAdditional user note: {req.user_note}" if req.user_note else ""
    prompt = f"""
We are analyzing the stock {ticker}.
The model predicts a next-day log return of {req.prediction:.5f}.
Inputs used:
- Today's log return (log_ret): {req.log_ret:.5f}
- 5-day moving average price (ma_5): {req.ma_5:.2f}
- 20-day moving average price (ma_20): {req.ma_20:.2f}
{user_note_text}
Please explain in clear, simple language:
1. What does a next-day log return of {req.prediction:.5f} mean
   in terms of possible price movement (up, down, or flat)?
2. How might the current return and moving averages contribute to this prediction?
3. Include 1–2 caveats about uncertainty and risk.
   Do NOT give direct buy/sell/hold advice.
"""
    explanation = call_ollama_chat(prompt)
    return ExplainResponse(
        ticker=ticker,
        explanation=explanation,
    )

@app.post("/predict-and-explain", response_model=PredictAndExplainResponse)
def predict_and_explain(req: PredictAndExplainRequest) -> PredictAndExplainResponse:
    """
    Convenience endpoint:
    - Runs /predict internally
    - Then calls /explain using the prediction
    """
    # First, run prediction
    pred_req = PredictRequest(
        log_ret=req.log_ret,
        ma_5=req.ma_5,
        ma_20=req.ma_20,
        ticker=req.ticker,
    )
    pred_res = predict(pred_req)
    # Then request explanation
    explain_req = ExplainRequest(
        log_ret=req.log_ret,
        ma_5=req.ma_5,
        ma_20=req.ma_20,
        prediction=pred_res.prediction,
        ticker=pred_res.ticker,
        user_note=req.user_note,
    )
    explain_res = explain(explain_req)
    return PredictAndExplainResponse(
        ticker=pred_res.ticker,
        prediction=pred_res.prediction,
        explanation=explain_res.explanation,
        features=pred_res.features,
    )