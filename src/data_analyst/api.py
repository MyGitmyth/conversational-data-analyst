from pathlib import Path
import os
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel,Field
from .analytics import seed,execute,plan_question
app=FastAPI(title="Conversational Data Analyst")
class Query(BaseModel):question:str=Field(min_length=1,max_length=2000)
@app.post("/ask")
def ask(body:Query):
    path=Path(os.getenv("ANALYTICS_DB",".cache/orders.sqlite3"))
    try:seed(path);return execute(path,plan_question(body.question))
    except ValueError as e:raise HTTPException(400,str(e)) from e
