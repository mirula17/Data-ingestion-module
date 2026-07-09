import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.main import app
from app.core.jira_client import JiraClient
from app.api.deps import get_ingestion_service
from app.core.ingestion import IngestionService

# Configure an in-memory SQLite database for unit tests
TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(name="db")
def db_fixture():
    Base.metadata.create_all(engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)

@pytest.fixture
def mock_jira_client():
    from unittest.mock import MagicMock
    mock = MagicMock(spec=JiraClient)
    # Default to returning an empty page to prevent infinite Mock loops in tests
    mock.fetch_issues_page.return_value = {"total": 0, "issues": []}
    return mock

@pytest.fixture
def test_ingestion_service(mock_jira_client):
    return IngestionService(jira_client=mock_jira_client)

@pytest.fixture(name="client")
def client_fixture(db, test_ingestion_service):
    """
    FastAPI TestClient fixture overriding DB session and Ingestion Service dependencies.
    Also patches app.api.endpoints.SessionLocal to target the SQLite test DB.
    """
    from unittest.mock import patch

    def override_get_db():
        yield db

    def override_get_ingestion_service():
        return test_ingestion_service

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_ingestion_service] = override_get_ingestion_service
    
    # Redirect background tasks to the test SQLite database instead of production Postgres
    with patch("app.api.endpoints.SessionLocal", TestingSessionLocal):
        with TestClient(app) as c:
            yield c
        
    app.dependency_overrides.clear()
