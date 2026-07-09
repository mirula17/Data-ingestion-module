from datetime import datetime
from typing import Any, Dict
from pydantic import BaseModel

class TicketRawDataBase(BaseModel):
    raw_json: Dict[str, Any]
    updated_at: datetime

class TicketRawDataCreate(TicketRawDataBase):
    pass

class TicketRawDataResponse(TicketRawDataBase):
    ticket_id: str

    model_config = {
        "from_attributes": True
    }
