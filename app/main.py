import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.config import settings
from app.database import Base, engine
from app.api.endpoints import router as api_router
from app.api.deps import get_ingestion_service
from app.core.scheduler import start_scheduler, shutdown_scheduler

# Configure application-wide logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan context manager handling application startup and shutdown tasks.
    """
    logger.info("Initializing database schema...")
    try:
        # Auto-create database tables (extremely convenient for rapid deployment/Docker startup)
        Base.metadata.create_all(bind=engine)
        logger.info("Database schema initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize database schema: {str(e)}")
        
    logger.info("Starting background scheduler...")
    try:
        # Fetch the shared IngestionService instance and start background sync
        service = get_ingestion_service()
        start_scheduler(service)
    except Exception as e:
        logger.error(f"Failed to start background scheduler: {str(e)}")
        
    yield
    
    logger.info("Shutting down background scheduler...")
    shutdown_scheduler()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Backend service that pulls tickets from Jira REST API, validates, cleans, and stores them in PostgreSQL.",
    version="1.0.0",
    lifespan=lifespan
)

# Register API routes
app.include_router(api_router)

@app.get("/", tags=["Health"])
def health_check():
    """
    Health check endpoint to verify that the API is running and reporting the config details.
    """
    return {
        "status": "healthy",
        "project": settings.PROJECT_NAME,
        "jira_url": settings.JIRA_URL,
        "sync_interval_minutes": settings.SYNC_INTERVAL_MINUTES
    }
