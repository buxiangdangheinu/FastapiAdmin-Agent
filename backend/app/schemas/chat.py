from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    conversation_id: UUID | None = None


class ChatTurn(BaseModel):
    question: str
    answer: str
    tools: list[str]
    created_at: datetime


class ConversationSummary(BaseModel):
    id: UUID
    title: str
    updated_at: datetime


class ConversationHistory(ConversationSummary):
    turns: list[ChatTurn]


class ChatResponse(BaseModel):
    conversation: ConversationSummary
    turn: ChatTurn


class AgentInfo(BaseModel):
    mode: Literal["demo", "model"]
    provider: str
    model: str
