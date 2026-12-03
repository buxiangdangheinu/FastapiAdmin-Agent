from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints


class DocumentCreate(BaseModel):
    filename: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    content: str = Field(min_length=1, max_length=50_000)


class KnowledgeDocument(BaseModel):
    id: int
    filename: str
    chunk_count: int


class DocumentImport(BaseModel):
    document: KnowledgeDocument
    duplicate: bool


class RagQuestion(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1_000)]


class RagSource(BaseModel):
    number: int
    filename: str
    chunk: int
    text: str
    similarity: float


class RagAnswer(BaseModel):
    answer: str
    sources: list[RagSource]


class ConversationTurn(RagAnswer):
    position: int
    question: str


class ConversationSummary(BaseModel):
    id: UUID
    title: str
    updated_at: str
    turn_count: int


class ConversationDetail(ConversationSummary):
    turns: list[ConversationTurn]
