import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "Customer Service & Escalation Intelligence Platform - Data Ingestion"
    LOG_LEVEL: str = "INFO"
    
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/jira_ingestion"
    
    JIRA_URL: str = "https://your-domain.atlassian.net"
    JIRA_EMAIL: str = "your-email@example.com"
    JIRA_API_TOKEN: str = "your-jira-api-token"
    JIRA_PROJECT_KEYS: str = "PROJ"
    
    SYNC_INTERVAL_MINUTES: int = 15
    BOOTSTRAP_DAYS: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def project_keys_list(self) -> List[str]:
        return [k.strip() for k in self.JIRA_PROJECT_KEYS.split(",") if k.strip()]

settings = Settings()
