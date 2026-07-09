from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.schemas.user import UserResponse

class AttachmentBase(BaseModel):
    id: str
    filename: str
    author_id: Optional[str] = None
    size: int
    mime_type: Optional[str] = None
    content_url: str
    created_at: datetime

class AttachmentCreate(AttachmentBase):
    pass

class AttachmentResponse(AttachmentBase):
    author: Optional[UserResponse] = None

    model_config = {
        "from_attributes": True
    }
