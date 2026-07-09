from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.schemas.user import UserResponse

class CommentBase(BaseModel):
    id: str
    body: str
    created_at: datetime
    updated_at: datetime
    author_id: Optional[str] = Field(default=None, description="Account ID of comment author")
    author_name: Optional[str] = Field(default="Unknown", description="Display name of comment author")
    author_email: Optional[str] = Field(default=None, description="Email address of comment author")

class CommentCreate(CommentBase):
    pass

class CommentResponse(CommentBase):
    ticket_id: str
    author: Optional[UserResponse] = None

    model_config = {
        "from_attributes": True
    }
