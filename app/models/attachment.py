from sqlalchemy import Column, String, Integer, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class JiraAttachment(Base):
    __tablename__ = "attachments"

    id = Column(String, primary_key=True, index=True)
    ticket_id = Column(String, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String, nullable=False)
    author_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    size = Column(Integer, nullable=False)
    mime_type = Column(String, nullable=True)
    content_url = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)

    ticket = relationship("JiraTicket", back_populates="attachments")
    author = relationship("User")
