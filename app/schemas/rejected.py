from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel

class RejectedRecordBase(BaseModel):
    job_id: Optional[int] = None
    ticket_id: Optional[str] = None
    ticket_key: Optional[str] = None
    error_message: str
    raw_json: Optional[Dict[str, Any]] = None
    rejected_at: datetime

class RejectedRecordCreate(RejectedRecordBase):
    pass

class RejectedRecordResponse(RejectedRecordBase):
    id: int

    model_config = {
        "from_attributes": True
    }
