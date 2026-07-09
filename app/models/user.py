from sqlalchemy import Column, String, Boolean
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)  # accountId in Jira
    display_name = Column(String, nullable=False)
    email_address = Column(String, nullable=True)
    active = Column(Boolean, nullable=True)
