from pydantic import BaseModel, Field
from typing import Literal

class OrderCreate(BaseModel):
    restaurant_id: str
    total: int = Field(gt=0, description="Total in paise")
class StatusUpdate(BaseModel):
    status: Literal["ACCEPTED", "READY", "PICKED_UP", "DELIVERED", "CANCELLED"]
class LocationPing(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
class SupportAsk(BaseModel):
    order_id: str
    question: str = Field(min_length=3, max_length=500)
