from pathlib import Path
from importlib.resources import files
from typing import Literal
import os
from importlib.util import find_spec
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from .analytics import seed, execute, plan_question, OllamaPlanner, METRICS, DIMENSIONS, REGIONS, PRODUCTS

app = FastAPI(title="Conversational Data Analyst", version="0.2.0")
def model_enabled(): return os.getenv("ENABLE_OLLAMA") == "1"
class Query(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    mode: Literal["rules","ollama"] = "rules"
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    return files("data_analyst").joinpath("demo.html").read_text(encoding="utf-8")
@app.get("/health")
def health():
    return {"status":"ok","model_enabled":model_enabled(),"duckdb_enabled":find_spec("duckdb") is not None,"model":os.getenv("OLLAMA_CHAT_MODEL","qwen3:4b")}
@app.get("/catalog")
def catalog():
    return {"metrics":list(METRICS),"dimensions":list(DIMENSIONS),"regions":sorted(REGIONS),"products":sorted(PRODUCTS)}
@app.post("/ask")
def ask(body: Query):
    if body.mode=="ollama" and not model_enabled():
        raise HTTPException(503,"Local model is disabled; start Ollama and set ENABLE_OLLAMA=1.")
    path=Path(os.getenv("ANALYTICS_DB",".cache/orders.sqlite3"))
    try:
        # The planner cannot execute SQL; all plans enter the same validated compiler.
        plan = OllamaPlanner(os.getenv("OLLAMA_CHAT_MODEL","qwen3:4b")).plan(body.question) if body.mode=="ollama" else plan_question(body.question)
        seed(path)
        return {**execute(path,plan),"mode":body.mode}
    except ValueError as e: raise HTTPException(400,str(e)) from e
    except (OSError, KeyError, TypeError) as e: raise HTTPException(502,"Local planning failed; no query was executed.") from e

@app.post("/verify")
def verify_query(body: Query):
    if body.mode!="rules": raise HTTPException(400,"Use rules mode for parity verification.")
    if find_spec("duckdb") is None: raise HTTPException(503,"Install the warehouse extra to enable verification.")
    from .parity import verify
    path=Path(os.getenv("ANALYTICS_DB",".cache/orders.sqlite3"))
    try:
        seed(path)
        return verify(path,plan_question(body.question))
    except ValueError as e:
        raise HTTPException(400,str(e)) from e
