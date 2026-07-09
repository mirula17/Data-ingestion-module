import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock
from app.core.ingestion import IngestionService
from app.models.ticket import JiraTicket
from app.models.comment import JiraComment
from app.models.job import IngestionJob

@pytest.fixture
def mock_jira_response():
    return {
        "total": 2,
        "issues": [
            {
                "id": "10001",
                "key": "PROJ-1",
                "fields": {
                    "summary": "Fix login page bug",
                    "description": "User is unable to log in.",
                    "status": {
                        "name": "To Do",
                        "statusCategory": {"name": "To Do"}
                    },
                    "priority": {"name": "High"},
                    "reporter": {
                        "displayName": "John Reporter",
                        "emailAddress": "john@report.com"
                    },
                    "created": "2026-07-09T10:00:00.000+0000",
                    "updated": "2026-07-09T10:30:00.000+0000",
                    "comment": {
                        "comments": [
                            {
                                "id": "20001",
                                "body": "This is a comment",
                                "created": "2026-07-09T10:15:00.000+0000",
                                "updated": "2026-07-09T10:15:00.000+0000",
                                "author": {
                                    "displayName": "Jane Expert",
                                    "emailAddress": "jane@expert.com"
                                }
                            }
                        ]
                    }
                }
            },
            # Malformed issue (missing status) to test validation validation rejection
            {
                "id": "10002",
                "key": "PROJ-2",
                "fields": {
                    "summary": "Invalid Bug",
                    "created": "2026-07-09T10:00:00.000+0000",
                    "updated": "2026-07-09T10:30:00.000+0000"
                    # status is missing!
                }
            }
        ]
    }

def test_ingestion_service_execution(db, mock_jira_client, test_ingestion_service, mock_jira_response):
    # Setup mocks
    mock_jira_client.fetch_issues_page.return_value = mock_jira_response
    
    # Start the job
    job = test_ingestion_service.start_job(db, trigger_type="MANUAL")
    assert job.status == "RUNNING"
    assert job.tickets_processed == 0
    assert job.tickets_failed == 0
    
    # Run the ETL
    test_ingestion_service.execute_job(db, job)
    
    # Re-fetch job
    db.refresh(job)
    assert job.status == "COMPLETED"
    assert job.tickets_processed == 1  # 1 succeeded
    assert job.tickets_failed == 1     # 1 failed (malformed status)
    assert job.ended_at is not None
    
    # Verify DB content
    ticket = db.query(JiraTicket).filter(JiraTicket.id == "10001").first()
    assert ticket is not None
    assert ticket.key == "PROJ-1"
    assert ticket.summary == "Fix login page bug"
    assert ticket.priority_name == "High"
    assert ticket.reporter_name == "John Reporter"
    assert ticket.reporter_email == "john@report.com"
    
    # Verify comments
    assert len(ticket.comments) == 1
    comment = ticket.comments[0]
    assert comment.id == "20001"
    assert comment.body == "This is a comment"
    assert comment.author_name == "Jane Expert"

def test_ingestion_service_concurrency_lock(db, mock_jira_client, test_ingestion_service, mock_jira_response):
    mock_jira_client.fetch_issues_page.return_value = {"total": 0, "issues": []}
    
    # Start first job
    job1 = test_ingestion_service.start_job(db, trigger_type="MANUAL")
    assert job1.status == "RUNNING"
    
    # Attempting to start second job must raise RuntimeError due to lock
    with pytest.raises(RuntimeError, match="An ingestion job is already running"):
        test_ingestion_service.start_job(db, trigger_type="SCHEDULED")
        
    # Complete job1, which releases the lock
    test_ingestion_service.execute_job(db, job1)
    
    # Now starting second job should succeed
    job2 = test_ingestion_service.start_job(db, trigger_type="SCHEDULED")
    assert job2.status == "RUNNING"
    test_ingestion_service.execute_job(db, job2)
