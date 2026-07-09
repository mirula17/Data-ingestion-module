from datetime import datetime, timezone
import pytest
from app.models.ticket import JiraTicket
from app.models.job import IngestionJob

def test_health_check(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert "sync_interval_minutes" in response.json()

def test_trigger_ingestion_success(client, db):
    response = client.post("/api/v1/ingest/trigger")
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "RUNNING"
    assert data["trigger_type"] == "MANUAL"
    
    # Verify job record in database
    job = db.query(IngestionJob).filter(IngestionJob.id == data["id"]).first()
    assert job is not None

def test_trigger_ingestion_conflict(client, db, test_ingestion_service):
    # Lock the service manually
    test_ingestion_service._lock.acquire()
    try:
        response = client.post("/api/v1/ingest/trigger")
        assert response.status_code == 409
        assert "already running" in response.json()["detail"]
    finally:
        test_ingestion_service._lock.release()

def test_get_job_status(client, db):
    # Insert test job
    job = IngestionJob(
        trigger_type="SCHEDULED",
        status="COMPLETED",
        started_at=datetime.now(timezone.utc),
        ended_at=datetime.now(timezone.utc),
        tickets_processed=5,
        tickets_failed=0
    )
    db.add(job)
    db.commit()
    
    response = client.get(f"/api/v1/ingest/status/{job.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "COMPLETED"
    assert data["tickets_processed"] == 5

def test_get_job_status_not_found(client):
    response = client.get("/api/v1/ingest/status/9999")
    assert response.status_code == 404

def test_get_job_history(client, db):
    # Insert multiple jobs
    job1 = IngestionJob(
        trigger_type="MANUAL",
        status="COMPLETED",
        started_at=datetime.now(timezone.utc) - round(10, 0) * timezone.utc.dst(None) if timezone.utc.dst(None) else datetime.now(timezone.utc), # offset a bit
        tickets_processed=1
    )
    job2 = IngestionJob(
        trigger_type="SCHEDULED",
        status="FAILED",
        started_at=datetime.now(timezone.utc),
        tickets_processed=0
    )
    db.add_all([job1, job2])
    db.commit()
    
    response = client.get("/api/v1/ingest/history")
    assert response.status_code == 200
    jobs = response.json()
    assert len(jobs) >= 2
    # Check sorting order (newest first)
    assert jobs[0]["trigger_type"] == "SCHEDULED"

def test_list_tickets_and_filtering(client, db):
    # Insert a ticket
    ticket = JiraTicket(
        id="123",
        key="PROJ-123",
        summary="Server CPU spike",
        description="CPU is at 100% on the web node.",
        status_name="Closed",
        status_category="Done",
        priority_name="Highest",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        synced_at=datetime.now(timezone.utc)
    )
    db.add(ticket)
    db.commit()
    
    # Test list tickets
    response = client.get("/api/v1/tickets")
    assert response.status_code == 200
    tickets = response.json()
    assert len(tickets) == 1
    assert tickets[0]["key"] == "PROJ-123"
    
    # Test filtering by project
    response = client.get("/api/v1/tickets?project=PROJ")
    assert len(response.json()) == 1
    response = client.get("/api/v1/tickets?project=OTHER")
    assert len(response.json()) == 0
    
    # Test filtering by status
    response = client.get("/api/v1/tickets?status=Closed")
    assert len(response.json()) == 1
    response = client.get("/api/v1/tickets?status=Open")
    assert len(response.json()) == 0
    
    # Test text search
    response = client.get("/api/v1/tickets?search=spike")
    assert len(response.json()) == 1
    response = client.get("/api/v1/tickets?search=database")
    assert len(response.json()) == 0

def test_get_ticket_details(client, db):
    ticket = JiraTicket(
        id="101",
        key="HELP-101",
        summary="User password reset request",
        status_name="New",
        status_category="To Do",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        synced_at=datetime.now(timezone.utc)
    )
    db.add(ticket)
    db.commit()
    
    response = client.get(f"/api/v1/tickets/{ticket.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["key"] == "HELP-101"
    assert data["summary"] == "User password reset request"

def test_get_ticket_details_not_found(client):
    response = client.get("/api/v1/tickets/99999")
    assert response.status_code == 404
