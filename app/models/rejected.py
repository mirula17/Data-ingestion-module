from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, ForeignKey
from app.database import Base
from datetime import datetime, timezone

class RejectedRecord(Base):
    __tablename__ = "rejected_records"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("ingestion_jobs.id", ondelete="SET NULL"), nullable=True)
    ticket_id = Column(String, nullable=True)
    ticket_key = Column(String, nullable=True)
    error_message = Column(Text, nullable=False)
    raw_json = Column(JSON, nullable=True)
    rejected_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
