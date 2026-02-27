import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import traceback
from datetime import datetime
from celery import Celery
from dotenv import load_dotenv

load_dotenv()

# -----------------------------------------
# Celery App Configuration
# -----------------------------------------

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "financial_analyzer",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    # Task settings
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,

    # Retry & timeout settings (keep light for i3/8GB)
    task_soft_time_limit=300,   # 5 min soft limit
    task_time_limit=360,         # 6 min hard limit
    task_acks_late=True,         # Only acknowledge after task completes
    worker_prefetch_multiplier=1,  # Don't prefetch — fair scheduling

    # Result expiry (keep DB as source of truth; Celery results expire after 1 hour)
    result_expires=3600,

    # Concurrency note: set via CLI flag --concurrency
    # Recommended for i3 8GB: --concurrency=2

    # Routing — all tasks go to 'analysis' queue
    task_routes={
        "celery_worker.analyze_document_task": {"queue": "analysis"},
    },
    task_default_queue="analysis",
)


# -----------------------------------------
# Analysis Task
# -----------------------------------------

@celery_app.task(
    bind=True,
    name="celery_worker.analyze_document_task",
    max_retries=2,
    default_retry_delay=10,
)
def analyze_document_task(self, task_id: str, file_path: str, query: str):
    """
    Celery task: runs CrewAI financial analysis asynchronously.

    Args:
        task_id:   UUID string — used to update the DB record
        file_path: Path to the saved PDF on disk
        query:     User's analysis query
    """
    from database import get_db_context, update_analysis_status
    from agents import financial_analyst
    from task import analyze_financial_document
    from tools import FinancialDocumentTool
    from crewai import Crew, Process

    # Mark as processing
    with get_db_context() as db:
        update_analysis_status(db, task_id, "processing")

    try:
        # Extract document text
        document_text = FinancialDocumentTool()._run(path=file_path)

        # Run CrewAI analysis
        financial_crew = Crew(
            agents=[financial_analyst],
            tasks=[analyze_financial_document],
            process=Process.sequential,
        )

        result = financial_crew.kickoff({
            "query": query,
            "document_content": document_text,
        })

        analysis_text = str(result)

        # Save completed result
        with get_db_context() as db:
            update_analysis_status(db, task_id, "completed", analysis=analysis_text)

        return {"status": "completed", "task_id": task_id}

    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {str(exc)}\n{traceback.format_exc()}"
        print(f"[Celery] Task {task_id} FAILED: {error_msg}")

        # Save failure to DB
        with get_db_context() as db:
            update_analysis_status(db, task_id, "failed", error=error_msg)

        # Retry up to max_retries times
        try:
            raise self.retry(exc=exc, countdown=10)
        except self.MaxRetriesExceededError:
            pass  # Already saved as failed above

        return {"status": "failed", "task_id": task_id}

    finally:
        # Clean up uploaded PDF file after processing
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass