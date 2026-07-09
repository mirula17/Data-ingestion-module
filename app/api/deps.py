from app.config import settings
from app.core.jira_client import JiraClient
from app.core.ingestion import IngestionService

# Singleton instances of client and service initialized once at app startup
jira_client = JiraClient(
    jira_url=settings.JIRA_URL,
    email=settings.JIRA_EMAIL,
    api_token=settings.JIRA_API_TOKEN
)

ingestion_service = IngestionService(jira_client=jira_client)

def get_ingestion_service() -> IngestionService:
    """
    Dependency provider to retrieve the global IngestionService instance.
    """
    return ingestion_service
