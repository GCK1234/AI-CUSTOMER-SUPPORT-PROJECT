from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    intent: str
    status: str
    requires_human: bool
    state: dict[str, Any]


class OrderResponse(BaseModel):
    id: str
    customer_name: str
    status: str
    total: float
    items: list[dict[str, Any]]
    tracking_number: str | None = None


class TicketCreate(BaseModel):
    conversation_id: str
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=4000)
    category: str = "general"
    priority: str = "normal"


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: str
    subject: str
    description: str
    category: str
    priority: str
    status: str
    created_at: datetime
