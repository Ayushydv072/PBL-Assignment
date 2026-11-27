"""Notes & To-Do REST API built with FastAPI and PostgreSQL (SQLAlchemy)."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import logging
import os
import time
from typing import Generator, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Boolean, DateTime, Integer, String, Text, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


APP_NAME = os.environ.get("APP_NAME", "Notes & To-Do API")
APP_VERSION = "1.0.0"
APP_SECRET = os.environ.get("APP_SECRET", "dev-secret-key")
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./notes.db")

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("notes-api")

engine_kwargs = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class NoteModel(Base):
    """Database table for notes and to-do items."""

    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(60), default="General", nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class NoteCreate(BaseModel):
    """Request payload for creating a note."""

    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(default="", max_length=5000)
    category: str = Field(default="General", min_length=1, max_length=60)
    completed: bool = False


class NoteUpdate(BaseModel):
    """Request payload for updating a note."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    content: Optional[str] = Field(default=None, max_length=5000)
    category: Optional[str] = Field(default=None, min_length=1, max_length=60)
    completed: Optional[bool] = None


class NoteOut(BaseModel):
    """Serialized note response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    category: str
    completed: bool
    created_at: datetime
    updated_at: datetime


def get_db() -> Generator[Session, None, None]:
    """Provide a transactional database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def db_backend_name() -> str:
    """Return a clean label for the configured database backend."""
    return "postgresql" if DATABASE_URL.startswith("postgresql") else "sqlite"


def get_note_or_404(db: Session, note_id: int) -> NoteModel:
    """Fetch a note by ID or raise a 404 HTTPException."""
    note = db.get(NoteModel, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return note


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=APP_NAME, version=APP_VERSION, lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Emit structured JSON request logs without leaking secrets."""
    start = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            json.dumps(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "method": request.method,
                    "path": request.url.path,
                    "status": status_code,
                    "duration_ms": duration_ms,
                }
            )
        )


@app.get("/")
def root():
    """Return service metadata and runtime status."""
    return {
        "application": APP_NAME,
        "framework": "FastAPI",
        "status": "running",
        "database": db_backend_name(),
        "version": APP_VERSION,
        "secret_configured": bool(APP_SECRET),
    }


@app.get("/health")
def health(db: Session = Depends(get_db)):
    """Verify application and database connectivity."""
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": db_backend_name()}
    except Exception as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "database": db_backend_name(), "detail": str(exc)},
        )


@app.get("/notes", response_model=List[NoteOut])
def list_notes(
    completed: Optional[bool] = Query(default=None),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """List notes with optional completion and category filters."""
    query = db.query(NoteModel)
    if completed is not None:
        query = query.filter(NoteModel.completed == completed)
    if category is not None:
        query = query.filter(NoteModel.category == category.strip())
    return query.order_by(NoteModel.id.asc()).all()


@app.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteCreate, db: Session = Depends(get_db)):
    """Create a new note or to-do item."""
    now = datetime.now(timezone.utc)
    note = NoteModel(
        title=payload.title.strip(),
        content=payload.content.strip(),
        category=payload.category.strip() or "General",
        completed=payload.completed,
        created_at=now,
        updated_at=now,
    )
    if not note.title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Title cannot be blank",
        )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@app.get("/notes/{note_id}", response_model=NoteOut)
def get_note(note_id: int, db: Session = Depends(get_db)):
    """Retrieve a single note by ID."""
    return get_note_or_404(db, note_id)


@app.put("/notes/{note_id}", response_model=NoteOut)
def update_note(note_id: int, payload: NoteUpdate, db: Session = Depends(get_db)):
    """Update fields on an existing note."""
    note = get_note_or_404(db, note_id)
    updates = payload.model_dump(exclude_unset=True)
    if "title" in updates:
        cleaned_title = updates["title"].strip()
        if not cleaned_title:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Title cannot be blank",
            )
        note.title = cleaned_title
    if "content" in updates:
        note.content = updates["content"].strip()
    if "category" in updates:
        note.category = updates["category"].strip() or "General"
    if "completed" in updates:
        note.completed = updates["completed"]
    note.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(note)
    return note


@app.patch("/notes/{note_id}/toggle", response_model=NoteOut)
def toggle_note(note_id: int, db: Session = Depends(get_db)):
    """Toggle the completed flag of a note."""
    note = get_note_or_404(db, note_id)
    note.completed = not note.completed
    note.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(note)
    return note


@app.delete("/notes/{note_id}")
def delete_note(note_id: int, db: Session = Depends(get_db)):
    """Delete a note by ID."""
    note = get_note_or_404(db, note_id)
    db.delete(note)
    db.commit()
    return {"deleted": True, "id": note_id}


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
