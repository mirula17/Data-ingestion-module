import logging
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status, Query
from sqlalchemy import text
from sqlalchemy.orm import Session, selectinload
from app.database import get_db, SessionLocal
from app.config import settings
from app.api.deps import get_ingestion_service
from app.core.ingestion import IngestionService
from app.models.job import IngestionJob
from app.models.ticket import JiraTicket
from app.schemas.job import JobResponse
from app.schemas.ticket import TicketResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")

def run_background_sync(service: IngestionService, job_id: int):
    """
    Background worker function that runs the sync within a new database session.
    """
    db = SessionLocal()
    try:
        # Re-fetch the job record in the new session
        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if job:
            service.execute_job(db, job)
    except Exception as e:
        logger.error(f"Manual sync background execution failed for job #{job_id}: {str(e)}")
    finally:
        db.close()

@router.post(
    "/ingest/trigger",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobResponse,
    summary="Trigger manual ingestion",
    description="Starts the Jira ingestion process asynchronously in the background. Returns details of the running job."
)
def trigger_ingestion(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service)
):
    # Check if lock is already held to prevent overlapping jobs
    if service._lock.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An ingestion job is already running."
        )
    
    try:
        # Synchronously register the job and acquire the lock
        job = service.start_job(db, trigger_type="MANUAL")
        
        # Dispatch the ETL pipeline execution to FastAPI's background thread
        background_tasks.add_task(run_background_sync, service, job.id)
        
        return job
    except RuntimeError as re:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(re)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start ingestion job: {str(e)}"
        )

@router.get(
    "/ingest/status/{job_id}",
    response_model=JobResponse,
    summary="Get sync job status",
    description="Retrieves the execution status and metrics of a specific ingestion job."
)
def get_job_status(job_id: int, db: Session = Depends(get_db)):
    job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ingestion job #{job_id} not found."
        )
    return job

@router.get(
    "/ingest/history",
    response_model=List[JobResponse],
    summary="Get sync jobs history",
    description="Retrieves a paginated list of previous sync jobs ordered by start time descending."
)
def get_job_history(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    jobs = db.query(IngestionJob).order_by(IngestionJob.started_at.desc()).offset(skip).limit(limit).all()
    return jobs

@router.get(
    "/tickets",
    response_model=List[TicketResponse],
    summary="Search ingested tickets",
    description="Searches and filters ingested Jira tickets. Supports pagination, project key filtering, status, priority, and text search."
)
def list_tickets(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    project: Optional[str] = Query(default=None, description="Filter by project key, e.g. PROJ"),
    status_filter: Optional[str] = Query(default=None, alias="status", description="Filter by exact status name"),
    priority: Optional[str] = Query(default=None, description="Filter by standardized priority"),
    search: Optional[str] = Query(default=None, description="Search summary or description (case-insensitive)"),
    db: Session = Depends(get_db)
):
    # Eagerly load comments to avoid N+1 SELECT queries
    query = db.query(JiraTicket).options(selectinload(JiraTicket.comments))
    
    if project:
        # Match keys starting with project code (e.g. 'PROJ-%')
        query = query.filter(JiraTicket.key.ilike(f"{project}-%"))
        
    if status_filter:
        query = query.filter(JiraTicket.status_name.ilike(status_filter))
        
    if priority:
        query = query.filter(JiraTicket.priority_name.ilike(priority))
        
    if search:
        query = query.filter(
            JiraTicket.summary.ilike(f"%{search}%") | 
            JiraTicket.description.ilike(f"%{search}%")
        )
        
    # Order tickets by last updated time descending
    tickets = query.order_by(JiraTicket.updated_at.desc()).offset(skip).limit(limit).all()
    return tickets

@router.get(
    "/tickets/{ticket_id}",
    response_model=TicketResponse,
    summary="Get ticket details",
    description="Retrieves the detailed record of an ingested ticket, including its comments."
)
def get_ticket(ticket_id: str, db: Session = Depends(get_db)):
    ticket = db.query(JiraTicket).options(selectinload(JiraTicket.comments)).filter(JiraTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket with ID '{ticket_id}' not found."
        )
    return ticket

@router.get(
    "/health",
    summary="Health check",
    description="Verifies API and database connectivity."
)
def get_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        db_status = "disconnected"
    return {
        "status": "healthy",
        "database": db_status,
        "version": "1.0"
    }
