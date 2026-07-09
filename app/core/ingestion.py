import logging
import threading
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from app.config import settings
from app.core.jira_client import JiraClient
from app.models.job import IngestionJob
from app.models.ticket import JiraTicket
from app.models.comment import JiraComment
from app.models.user import User
from app.models.attachment import JiraAttachment
from app.models.label import JiraLabel
from app.models.component import JiraComponent
from app.models.history import JiraTicketHistory
from app.models.raw_data import JiraTicketRawData
from app.models.rejected import RejectedRecord
from app.schemas.ticket import JiraRawParser

logger = logging.getLogger(__name__)

class IngestionService:
    # Class-level lock to prevent concurrent ingestion executions in the same process
    _lock = threading.Lock()
    
    def __init__(self, jira_client: JiraClient):
        self.jira_client = jira_client

    def start_job(self, db: Session, trigger_type: str) -> IngestionJob:
        """
        Synchronously attempts to acquire the execution lock and logs a RUNNING job in the database.
        Returns the created IngestionJob database record.
        """
        acquired = self._lock.acquire(blocking=False)
        if not acquired:
            logger.warning("Ingestion job rejected: Another sync job is currently running.")
            raise RuntimeError("An ingestion job is already running.")
            
        try:
            job = IngestionJob(
                trigger_type=trigger_type,
                status="RUNNING",
                started_at=datetime.now(timezone.utc),
                tickets_processed=0,
                tickets_failed=0
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            logger.info(f"Ingestion job #{job.id} registered. Trigger: {trigger_type}")
            return job
        except Exception:
            self._lock.release()
            raise

    def execute_job(self, db: Session, job: IngestionJob) -> IngestionJob:
        """
        Runs the extraction, validation, and loading phases (ETL).
        Guarantees lock release and updates the job log metadata.
        """
        logger.info(f"Executing ETL pipeline for job #{job.id}...")
        try:
            # Determine updated_since timestamp
            # Retrieve latest updated ticket in local DB
            latest_ticket = db.query(JiraTicket).order_by(JiraTicket.updated_at.desc()).first()
            if latest_ticket:
                updated_since = latest_ticket.updated_at
                logger.info(f"Incremental sync: retrieving issues updated since: {updated_since}")
            else:
                # Bootstrap lookback
                updated_since = datetime.now(timezone.utc) - timedelta(days=settings.BOOTSTRAP_DAYS)
                logger.info(f"First-time sync (Bootstrap): retrieving issues updated since: {updated_since}")
                
            processed_count = 0
            failed_count = 0
            start_at = 0
            max_results = 50
            
            while True:
                response = self.jira_client.fetch_issues_page(
                    project_keys=settings.project_keys_list,
                    updated_since=updated_since,
                    start_at=start_at,
                    max_results=max_results
                )
                
                issues = response.get("issues", [])
                total = response.get("total", 0)
                
                if not issues:
                    logger.info("No issues returned from Jira API. Sync complete.")
                    break
                    
                for issue_data in issues:
                    try:
                        # Parse, validate, and clean
                        parsed = JiraRawParser.parse_raw_issue(issue_data)
                        
                        # Step 1: Upsert referenced users
                        for user_data in parsed.users:
                            db_user = db.query(User).filter(User.id == user_data.id).first()
                            if not db_user:
                                db_user = User(id=user_data.id)
                                db.add(db_user)
                            db_user.display_name = user_data.display_name
                            db_user.email_address = user_data.email_address
                            db_user.active = user_data.active
                        
                        # Flush user additions/edits so they exist for FK constraints
                        db.flush()
                        
                        # Step 2: Find existing ticket or create new
                        db_ticket = db.query(JiraTicket).filter(JiraTicket.id == parsed.id).first()
                        if not db_ticket:
                            db_ticket = JiraTicket(id=parsed.id)
                            db.add(db_ticket)
                            
                        # Step 3: Update ticket attributes
                        db_ticket.key = parsed.key
                        db_ticket.summary = parsed.summary
                        db_ticket.description = parsed.description
                        db_ticket.status_name = parsed.status_name
                        db_ticket.status_category = parsed.status_category
                        db_ticket.priority_name = parsed.priority_name
                        db_ticket.reporter_id = parsed.reporter_id
                        db_ticket.reporter_name = parsed.reporter_name
                        db_ticket.reporter_email = parsed.reporter_email
                        db_ticket.created_at = parsed.created_at
                        db_ticket.updated_at = parsed.updated_at
                        db_ticket.synced_at = datetime.now(timezone.utc)
                        db_ticket.raw_json = parsed.raw_json
                        
                        # Step 4: Replace comments
                        db_ticket.comments = [
                            JiraComment(
                                id=c.id,
                                author_id=c.author_id,
                                author_name=c.author_name,
                                author_email=c.author_email,
                                body=c.body,
                                created_at=c.created_at,
                                updated_at=c.updated_at
                            )
                            for c in parsed.comments
                        ]
                        
                        # Step 5: Replace attachments
                        db_ticket.attachments = [
                            JiraAttachment(
                                id=att.id,
                                filename=att.filename,
                                author_id=att.author_id,
                                size=att.size,
                                mime_type=att.mime_type,
                                content_url=att.content_url,
                                created_at=att.created_at
                            )
                            for att in parsed.attachments
                        ]
                        
                        # Step 6: Replace labels
                        db_ticket.labels = [
                            JiraLabel(
                                name=lbl.name
                            )
                            for lbl in parsed.labels
                        ]
                        
                        # Step 7: Replace components
                        db_ticket.components = [
                            JiraComponent(
                                id=comp.id,
                                name=comp.name
                            )
                            for comp in parsed.components
                        ]
                        
                        # Step 8: Replace history/changelog
                        db_ticket.history = [
                            JiraTicketHistory(
                                history_id=hist.history_id,
                                author_name=hist.author_name,
                                created_at=hist.created_at,
                                field=hist.field,
                                from_string=hist.from_string,
                                to_string=hist.to_string
                            )
                            for hist in parsed.history
                        ]
                        
                        # Step 9: Replace raw data
                        if parsed.raw_data:
                            db_ticket.raw_data = JiraTicketRawData(
                                raw_json=parsed.raw_data.raw_json,
                                updated_at=parsed.raw_data.updated_at
                            )
                        
                        db.commit()
                        processed_count += 1
                        
                    except Exception as ve:
                        # Log error, rollback transaction for this issue, and track metrics
                        logger.error(f"Failed to process issue (ID: {issue_data.get('id', 'unknown')}, Key: {issue_data.get('key', 'unknown')}): {str(ve)}")
                        db.rollback()
                        failed_count += 1
                        
                        # Save details inside rejected_records table
                        try:
                            rejected = RejectedRecord(
                                job_id=job.id,
                                ticket_id=issue_data.get("id"),
                                ticket_key=issue_data.get("key"),
                                error_message=str(ve),
                                raw_json=issue_data
                            )
                            db.add(rejected)
                            db.commit()
                        except Exception as write_err:
                            logger.error(f"Failed to write rejected record to database: {str(write_err)}")
                            db.rollback()
                        
                start_at += max_results
                if start_at >= total:
                    break
            
            # Re-fetch job to update it within the current transaction session
            db.refresh(job)
            job.status = "COMPLETED"
            job.tickets_processed = processed_count
            job.tickets_failed = failed_count
            job.ended_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(job)
            
            logger.info(f"Ingestion job #{job.id} finished successfully. Processed: {processed_count}, Failed: {failed_count}")
            return job
            
        except Exception as e:
            logger.exception(f"Fatal exception during ingestion job #{job.id}: {str(e)}")
            try:
                db.rollback()
                db.refresh(job)
                job.status = "FAILED"
                job.error_message = str(e)
                job.ended_at = datetime.now(timezone.utc)
                db.commit()
                db.refresh(job)
            except Exception as db_err:
                logger.error(f"Failed to update job status to FAILED in DB: {str(db_err)}")
            raise
            
        finally:
            self._lock.release()
            logger.info("Ingestion job lock released.")
