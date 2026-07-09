from typing import Optional
from pydantic import BaseModel

class UserBase(BaseModel):
    id: str  # accountId in Jira
    display_name: str
    email_address: Optional[str] = None
    active: Optional[bool] = None

class UserCreate(UserBase):
    pass

class UserResponse(UserBase):
    model_config = {
        "from_attributes": True
    }
