from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class JiraComponent(Base):
    __tablename__ = "components"

    id = Column(String, primary_key=True, index=True)
    ticket_id = Column(String, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)

    ticket = relationship("JiraTicket", back_populates="components")
