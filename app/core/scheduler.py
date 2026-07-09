import logging
from apscheduler.schedulers.background import BackgroundScheduler
from app.config import settings
from app.database import SessionLocal
from app.core.ingestion import IngestionService

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()

def scheduled_sync_job(ingestion_service: IngestionService):
    """
    Background job triggered by APScheduler.
    Instantiates a database session and runs the ingestion process.
    """
    logger.info("Executing scheduled sync job...")
    db = SessionLocal()
    try:
        job = ingestion_service.start_job(db, trigger_type="SCHEDULED")
        ingestion_service.execute_job(db, job)
    except RuntimeError:
        logger.info("Scheduled sync skipped: another ingestion job is currently running.")
    except Exception as e:
        logger.error(f"Scheduled sync job failed: {str(e)}")
    finally:
        db.close()

def start_scheduler(ingestion_service: IngestionService):
    """
    Schedules and starts the background sync scheduler.
    """
    if not scheduler.running:
        scheduler.add_job(
            scheduled_sync_job,
            "interval",
            minutes=settings.SYNC_INTERVAL_MINUTES,
            args=[ingestion_service],
            id="jira_sync",
            replace_existing=True
        )
        scheduler.start()
        logger.info(f"Scheduler started. Sync interval: {settings.SYNC_INTERVAL_MINUTES} minutes.")

def shutdown_scheduler():
    """
    Gracefully shuts down the background sync scheduler.
    """
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler shut down successfully.")
