from sqlalchemy import Column, String, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class JiraTicketRawData(Base):
    __tablename__ = "ticket_raw_data"

    ticket_id = Column(String, ForeignKey("tickets.id", ondelete="CASCADE"), primary_key=True, index=True)
    raw_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False)

    ticket = relationship("JiraTicket", back_populates="raw_data")
