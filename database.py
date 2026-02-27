import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager

# -----------------------------------------
# Database Configuration
# -----------------------------------------

# SQLite file-based database — no extra server needed
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./financial_analyzer.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # Required for SQLite with FastAPI
    echo=False  # Set True to see SQL logs during debugging
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# -----------------------------------------
# Database Models
# -----------------------------------------

class AnalysisResult(Base):
    """
    Stores each financial document analysis request and result.
    """
    __tablename__ = "analysis_results"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Task identification
    task_id = Column(String(100), unique=True, index=True, nullable=False)

    # Request info
    filename = Column(String(255), nullable=True)
    query = Column(Text, nullable=True)

    # Status: pending | processing | completed | failed
    status = Column(String(20), default="pending", nullable=False)

    # Result
    analysis = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)

    # Timing
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    # Optional: processing duration in seconds
    duration_seconds = Column(Float, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "task_id": self.task_id,
            "filename": self.filename,
            "query": self.query,
            "status": self.status,
            "analysis": self.analysis,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
        }


class User(Base):
    """
    Stores user data for tracking who submitted what.
    Simple model — can be extended with auth later.
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(String(100), unique=True, index=True, nullable=False)
    email = Column(String(255), nullable=True)
    name = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    total_analyses = Column(Integer, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "email": self.email,
            "name": self.name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "total_analyses": self.total_analyses,
        }


# -----------------------------------------
# Database Initialization
# -----------------------------------------

def init_db():
    """Create all tables if they don't exist."""
    Base.metadata.create_all(bind=engine)
    print("✅ Database initialized — tables created (SQLite: financial_analyzer.db)")


# -----------------------------------------
# Dependency for FastAPI routes
# -----------------------------------------

@contextmanager
def get_db_context():
    """Context manager for DB sessions (used in Celery worker)."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db():
    """FastAPI dependency for DB sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# -----------------------------------------
# CRUD Helper Functions
# -----------------------------------------

def create_analysis_record(db: Session, task_id: str, filename: str, query: str) -> AnalysisResult:
    """Create a new analysis record with 'pending' status."""
    record = AnalysisResult(
        task_id=task_id,
        filename=filename,
        query=query,
        status="pending",
        created_at=datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update_analysis_status(db: Session, task_id: str, status: str,
                            analysis: str = None, error: str = None) -> AnalysisResult:
    """Update the status and result of an analysis record."""
    record = db.query(AnalysisResult).filter(AnalysisResult.task_id == task_id).first()
    if not record:
        return None

    record.status = status

    if status == "processing":
        record.started_at = datetime.utcnow()

    if status in ("completed", "failed"):
        record.completed_at = datetime.utcnow()
        if record.started_at:
            delta = record.completed_at - record.started_at
            record.duration_seconds = round(delta.total_seconds(), 2)

    if analysis:
        record.analysis = analysis
    if error:
        record.error_message = error

    db.commit()
    db.refresh(record)
    return record


def get_analysis_by_task_id(db: Session, task_id: str) -> AnalysisResult:
    """Fetch an analysis record by task_id."""
    return db.query(AnalysisResult).filter(AnalysisResult.task_id == task_id).first()


def get_all_analyses(db: Session, skip: int = 0, limit: int = 50):
    """Fetch all analysis records (paginated)."""
    return db.query(AnalysisResult).order_by(
        AnalysisResult.created_at.desc()
    ).offset(skip).limit(limit).all()


def get_analyses_by_status(db: Session, status: str):
    """Fetch all analyses with a given status."""
    return db.query(AnalysisResult).filter(
        AnalysisResult.status == status
    ).order_by(AnalysisResult.created_at.desc()).all()