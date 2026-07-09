from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class JiraTicketHistory(Base):
    __tablename__ = "ticket_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    ticket_id = Column(String, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    history_id = Column(String, nullable=True)  # Jira's changelog/history entry ID
    author_name = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)
    field = Column(String, nullable=False)
    from_string = Column(Text, nullable=True)
    to_string = Column(Text, nullable=True)

    ticket = relationship("JiraTicket", back_populates="history")
