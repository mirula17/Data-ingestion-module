from sqlalchemy import Column, String, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class JiraTicket(Base):
    __tablename__ = "tickets"

    id = Column(String, primary_key=True, index=True)
    key = Column(String, unique=True, index=True, nullable=False)
    summary = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    status_name = Column(String, nullable=False)
    status_category = Column(String, nullable=False)
    priority_name = Column(String, nullable=True)
    reporter_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reporter_name = Column(String, nullable=True)
    reporter_email = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False)
    synced_at = Column(DateTime(timezone=True), nullable=False)
    raw_json = Column(JSON, nullable=True)

    # Establish relationships
    comments = relationship("JiraComment", back_populates="ticket", cascade="all, delete-orphan")
    attachments = relationship("JiraAttachment", back_populates="ticket", cascade="all, delete-orphan")
    labels = relationship("JiraLabel", back_populates="ticket", cascade="all, delete-orphan")
    components = relationship("JiraComponent", back_populates="ticket", cascade="all, delete-orphan")
    history = relationship("JiraTicketHistory", back_populates="ticket", cascade="all, delete-orphan")
    raw_data = relationship("JiraTicketRawData", back_populates="ticket", uselist=False, cascade="all, delete-orphan")
    
    reporter = relationship("User")
