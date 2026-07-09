from pydantic import BaseModel

class ComponentBase(BaseModel):
    id: str
    name: str

class ComponentCreate(ComponentBase):
    pass

class ComponentResponse(ComponentBase):
    model_config = {
        "from_attributes": True
    }
