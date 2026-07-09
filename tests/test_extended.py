import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock
from app.models.ticket import JiraTicket
from app.models.comment import JiraComment
from app.models.user import User
from app.models.attachment import JiraAttachment
from app.models.label import JiraLabel
from app.models.component import JiraComponent
from app.models.history import JiraTicketHistory
from app.models.raw_data import JiraTicketRawData
from app.models.rejected import RejectedRecord

@pytest.fixture
def mock_full_jira_response():
    return {
        "total": 1,
        "issues": [
            {
                "id": "10099",
                "key": "PROJ-99",
                "changelog": {
                    "histories": [
                        {
                            "id": "101",
                            "author": {
                                "accountId": "user-101",
                                "displayName": "Jane History Author",
                                "emailAddress": "jane.history@example.com",
                                "active": True
                            },
                            "created": "2026-07-09T11:00:00.000+0000",
                            "items": [
                                {
                                    "field": "status",
                                    "fieldtype": "jira",
                                    "from": "1",
                                    "fromString": "To Do",
                                    "to": "3",
                                    "toString": "In Progress"
                                }
                            ]
                        }
                    ]
                },
                "fields": {
                    "summary": "Full featured bug ticket",
                    "description": "This is a detailed description.",
                    "status": {
                        "name": "In Progress",
                        "statusCategory": {"name": "In Progress"}
                    },
                    "priority": {"name": "High"},
                    "reporter": {
                        "accountId": "user-202",
                        "displayName": "John Reporter",
                        "emailAddress": "john.rep@example.com",
                        "active": True
                    },
                    "created": "2026-07-09T10:00:00.000+0000",
                    "updated": "2026-07-09T11:00:00.000+0000",
                    "comment": {
                        "comments": [
                            {
                                "id": "20002",
                                "body": "Comment body",
                                "created": "2026-07-09T10:15:00.000+0000",
                                "updated": "2026-07-09T10:15:00.000+0000",
                                "author": {
                                    "accountId": "user-303",
                                    "displayName": "Alice Commenter",
                                    "emailAddress": "alice@example.com",
                                    "active": True
                                }
                            }
                        ]
                    },
                    "attachment": [
                        {
                            "id": "att-404",
                            "filename": "screenshot.png",
                            "size": 2048,
                            "mimeType": "image/png",
                            "content": "http://jira/attachments/att-404",
                            "created": "2026-07-09T10:05:00.000+0000",
                            "author": {
                                "accountId": "user-303",
                                "displayName": "Alice Commenter",
                                "emailAddress": "alice@example.com",
                                "active": True
                            }
                        }
                    ],
                    "labels": ["bug", "frontend"],
                    "components": [
                        {
                            "id": "comp-505",
                            "name": "UI Component"
                        }
                    ]
                }
            }
        ]
    }

def test_full_ingestion_success(db, mock_jira_client, test_ingestion_service, mock_full_jira_response):
    mock_jira_client.fetch_issues_page.return_value = mock_full_jira_response
    
    # Run the ingestion job
    job = test_ingestion_service.start_job(db, trigger_type="MANUAL")
    test_ingestion_service.execute_job(db, job)
    
    # Assert job metrics
    db.refresh(job)
    assert job.status == "COMPLETED"
    assert job.tickets_processed == 1
    assert job.tickets_failed == 0

    # Retrieve and verify ticket
    ticket = db.query(JiraTicket).filter(JiraTicket.id == "10099").first()
    assert ticket is not None
    assert ticket.key == "PROJ-99"
    assert ticket.summary == "Full featured bug ticket"
    assert ticket.reporter_id == "user-202"

    # Retrieve and verify users
    reporter = db.query(User).filter(User.id == "user-202").first()
    assert reporter is not None
    assert reporter.display_name == "John Reporter"
    assert reporter.email_address == "john.rep@example.com"

    # Verify relationships and cascading loads
    # Comments
    assert len(ticket.comments) == 1
    comment = ticket.comments[0]
    assert comment.id == "20002"
    assert comment.body == "Comment body"
    assert comment.author_id == "user-303"
    assert comment.author.display_name == "Alice Commenter"

    # Attachments
    assert len(ticket.attachments) == 1
    att = ticket.attachments[0]
    assert att.id == "att-404"
    assert att.filename == "screenshot.png"
    assert att.author_id == "user-303"
    assert att.author.display_name == "Alice Commenter"

    # Labels
    assert len(ticket.labels) == 2
    label_names = {lbl.name for lbl in ticket.labels}
    assert label_names == {"bug", "frontend"}

    # Components
    assert len(ticket.components) == 1
    comp = ticket.components[0]
    assert comp.id == "comp-505"
    assert comp.name == "UI Component"

    # History
    assert len(ticket.history) == 1
    hist = ticket.history[0]
    assert hist.history_id == "101"
    assert hist.author_name == "Jane History Author"
    assert hist.field == "status"
    assert hist.from_string == "To Do"
    assert hist.to_string == "In Progress"

    # Raw Data
    assert ticket.raw_data is not None
    assert ticket.raw_data.raw_json["key"] == "PROJ-99"

def test_ingestion_rejection_tracking(db, mock_jira_client, test_ingestion_service):
    # Setup mock response with a valid issue and an invalid issue (missing summary)
    mock_jira_client.fetch_issues_page.return_value = {
        "total": 2,
        "issues": [
            {
                "id": "201",
                "key": "PROJ-201",
                "fields": {
                    "summary": "Valid Ticket",
                    "status": {"name": "Open", "statusCategory": {"name": "To Do"}},
                    "created": "2026-07-09T10:00:00.000Z",
                    "updated": "2026-07-09T10:00:00.000Z"
                }
            },
            {
                "id": "202",
                "key": "PROJ-202",
                "fields": {
                    # summary is missing!
                    "status": {"name": "Open", "statusCategory": {"name": "To Do"}},
                    "created": "2026-07-09T10:00:00.000Z",
                    "updated": "2026-07-09T10:00:00.000Z"
                }
            }
        ]
    }
    
    # Run ingestion
    job = test_ingestion_service.start_job(db, trigger_type="MANUAL")
    test_ingestion_service.execute_job(db, job)

    db.refresh(job)
    assert job.tickets_processed == 1
    assert job.tickets_failed == 1

    # Verify valid ticket exists in DB
    ticket = db.query(JiraTicket).filter(JiraTicket.id == "201").first()
    assert ticket is not None
    assert ticket.summary == "Valid Ticket"

    # Verify invalid ticket does not exist as ticket
    ticket_failed = db.query(JiraTicket).filter(JiraTicket.id == "202").first()
    assert ticket_failed is None

    # Verify rejected record log exists
    rejected = db.query(RejectedRecord).filter(RejectedRecord.ticket_id == "202").first()
    assert rejected is not None
    assert rejected.ticket_key == "PROJ-202"
    assert "Summary is required" in rejected.error_message
    assert rejected.raw_json is not None
    assert rejected.job_id == job.id

def test_api_health_check(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert data["version"] == "1.0"
