from sqlalchemy import Column, Integer, String, Text, DateTime
from app.database import Base

class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    trigger_type = Column(String, nullable=False)  # "MANUAL" or "SCHEDULED"
    status = Column(String, nullable=False)        # "PENDING", "RUNNING", "COMPLETED", "FAILED"
    started_at = Column(DateTime(timezone=True), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    tickets_processed = Column(Integer, default=0, nullable=False)
    tickets_failed = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
