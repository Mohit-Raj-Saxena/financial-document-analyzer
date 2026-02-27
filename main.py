from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
import os
import uuid
import traceback

from crewai import Crew, Process
from agents import financial_analyst
from task import analyze_financial_document
from tools import FinancialDocumentTool
from database import (
    init_db, get_db,
    create_analysis_record, update_analysis_status,
    get_analysis_by_task_id, get_all_analyses, get_analyses_by_status,
    AnalysisResult
)
from sqlalchemy.orm import Session
from sqlalchemy import func

app = FastAPI(title="Financial Document Analyzer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    init_db()

def run_crew(query: str, file_path: str):
    document_text = FinancialDocumentTool()._run(path=file_path)
    financial_crew = Crew(
        agents=[financial_analyst],
        tasks=[analyze_financial_document],
        process=Process.sequential,
    )
    result = financial_crew.kickoff({
        "query": query,
        "document_content": document_text
    })
    return str(result)

async def save_upload(file: UploadFile, file_id: str) -> str:
    os.makedirs("data", exist_ok=True)
    file_path = f"data/financial_document_{file_id}.pdf"
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    return file_path

@app.get("/")
async def root():
    return {"message": "Financial Document Analyzer API is running"}

@app.post("/analyze")
async def analyze_document_sync(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
    db: Session = Depends(get_db),
):
    if not query or query.strip() == "":
        query = "Analyze this financial document for investment insights"

    task_id = str(uuid.uuid4())
    file_path = await save_upload(file, task_id)

    create_analysis_record(db, task_id, file.filename, query.strip())
    update_analysis_status(db, task_id, "processing")

    try:
        analysis = run_crew(query=query.strip(), file_path=file_path)
        update_analysis_status(db, task_id, "completed", analysis=analysis)
        return {
            "status": "completed",
            "task_id": task_id,
            "query": query,
            "analysis": analysis,
            "file_processed": file.filename,
        }
    except Exception as e:
        error_msg = traceback.format_exc()
        update_analysis_status(db, task_id, "failed", error=error_msg)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass

@app.post("/analyze/async")
async def analyze_document_async(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
    db: Session = Depends(get_db),
):
    if not query or query.strip() == "":
        query = "Analyze this financial document for investment insights"

    task_id = str(uuid.uuid4())
    file_path = await save_upload(file, task_id)

    create_analysis_record(db, task_id, file.filename, query.strip())

    try:
        from celery_worker import analyze_document_task
        analyze_document_task.apply_async(
            args=[task_id, file_path, query.strip()],
            task_id=task_id,
        )
    except Exception as e:
        update_analysis_status(db, task_id, "failed", error=str(e))
        raise HTTPException(
            status_code=503,
            detail=f"Queue unavailable: {str(e)}. Use POST /analyze instead."
        )

    return {
        "status": "queued",
        "task_id": task_id,
        "message": "Poll GET /task/{task_id} for result.",
        "poll_url": f"/task/{task_id}",
        "file_received": file.filename,
        "query": query.strip(),
    }

@app.get("/task/{task_id}")
async def get_task_status(task_id: str, db: Session = Depends(get_db)):
    record = get_analysis_by_task_id(db, task_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")
    return record.to_dict()

@app.get("/history")
async def list_analyses(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status: str = Query(default=None),
    db: Session = Depends(get_db),
):
    if status:
        records = get_analyses_by_status(db, status)[skip: skip + limit]
    else:
        records = get_all_analyses(db, skip=skip, limit=limit)
    return {
        "total": len(records),
        "results": [r.to_dict() for r in records],
    }

@app.get("/history/{task_id}")
async def get_analysis(task_id: str, db: Session = Depends(get_db)):
    record = get_analysis_by_task_id(db, task_id)
    if not record:
        raise HTTPException(status_code=404, detail="Not found")
    return record.to_dict()

@app.delete("/history/{task_id}")
async def delete_analysis(task_id: str, db: Session = Depends(get_db)):
    record = db.query(AnalysisResult).filter(AnalysisResult.task_id == task_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(record)
    db.commit()
    return {"message": f"Record {task_id} deleted."}

@app.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    total = db.query(func.count(AnalysisResult.id)).scalar()
    by_status = db.query(
        AnalysisResult.status, func.count(AnalysisResult.id)
    ).group_by(AnalysisResult.status).all()
    avg_duration = db.query(
        func.avg(AnalysisResult.duration_seconds)
    ).filter(AnalysisResult.status == "completed").scalar()
    return {
        "total_analyses": total,
        "by_status": {row[0]: row[1] for row in by_status},
        "avg_duration_seconds": round(avg_duration, 2) if avg_duration else None,
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=False)