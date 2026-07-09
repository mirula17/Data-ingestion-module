from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class TicketHistoryBase(BaseModel):
    history_id: Optional[str] = None
    author_name: Optional[str] = None
    created_at: datetime
    field: str
    from_string: Optional[str] = None
    to_string: Optional[str] = None

class TicketHistoryCreate(TicketHistoryBase):
    pass

class TicketHistoryResponse(TicketHistoryBase):
    id: int

    model_config = {
        "from_attributes": True
    }
