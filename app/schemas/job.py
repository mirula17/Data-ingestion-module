from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class JobResponse(BaseModel):
    id: int
    trigger_type: str
    status: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    tickets_processed: int
    tickets_failed: int
    error_message: Optional[str] = None

    model_config = {
        "from_attributes": True
    }
