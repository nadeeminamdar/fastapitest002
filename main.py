from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import Base, engine, get_db
from models import Candidate, Interview
from schemas import (
    CandidateCreate,
    CandidateRead,
    InterviewCreate,
    InterviewRead,
    InterviewUpdate,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Creates tables on startup (use Alembic migrations in production)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="Recruitment API", lifespan=lifespan)


# --- Candidate Endpoints ---


@app.post("/candidates", response_model=CandidateRead, status_code=status.HTTP_201_CREATED)
async def create_candidate(payload: CandidateCreate, db: AsyncSession = Depends(get_db)):
    candidate = Candidate(**payload.model_dump())
    db.add(candidate)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A candidate with this email already exists.",
        )

    # Reload with relationships eager-loaded
    result = await db.execute(
        select(Candidate)
        .options(selectinload(Candidate.interviews))
        .where(Candidate.id == candidate.id)
    )
    return result.scalar_one()


@app.get("/candidates", response_model=list[CandidateRead])
async def list_candidates(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Candidate).options(selectinload(Candidate.interviews)).order_by(Candidate.id)
    )
    return result.scalars().all()


@app.get("/candidates/{candidate_id}", response_model=CandidateRead)
async def get_candidate(candidate_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Candidate)
        .options(selectinload(Candidate.interviews))
        .where(Candidate.id == candidate_id)
    )
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return candidate


@app.delete("/candidates/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_candidate(candidate_id: int, db: AsyncSession = Depends(get_db)):
    candidate = await db.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    await db.delete(candidate)
    await db.commit()


# --- Interview Endpoints ---


@app.post("/interviews", response_model=InterviewRead, status_code=status.HTTP_201_CREATED)
async def schedule_interview(payload: InterviewCreate, db: AsyncSession = Depends(get_db)):
    candidate = await db.get(Candidate, payload.candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    interview = Interview(**payload.model_dump())
    db.add(interview)
    await db.commit()
    await db.refresh(interview)
    return interview


@app.get("/candidates/{candidate_id}/interviews", response_model=list[InterviewRead])
async def list_candidate_interviews(candidate_id: int, db: AsyncSession = Depends(get_db)):
    candidate = await db.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    result = await db.execute(
        select(Interview)
        .where(Interview.candidate_id == candidate_id)
        .order_by(Interview.scheduled_at)
    )
    return result.scalars().all()


@app.patch("/interviews/{interview_id}", response_model=InterviewRead)
async def update_interview(
    interview_id: int, payload: InterviewUpdate, db: AsyncSession = Depends(get_db)
):
    interview = await db.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(interview, field, value)

    await db.commit()
    await db.refresh(interview)
    return interview
