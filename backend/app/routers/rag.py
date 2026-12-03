from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse

from app.schemas.rag import (
    ConversationDetail,
    ConversationSummary,
    DocumentCreate,
    DocumentImport,
    KnowledgeDocument,
    RagAnswer,
    RagQuestion,
    RagSource,
)
from app.services.rag import HISTORY_TURNS, RagService


router = APIRouter(prefix="/api/rag", tags=["rag"])


def get_service(request: Request) -> RagService:
    return request.app.state.rag


Service = Annotated[RagService, Depends(get_service)]


@router.get("/documents")
def list_documents(service: Service) -> list[KnowledgeDocument]:
    return service.knowledge_base.list_documents()


@router.post("/documents")
def import_document(payload: DocumentCreate, service: Service) -> DocumentImport:
    return service.import_document(payload)


@router.post("/chat")
def ask(payload: RagQuestion, service: Service) -> RagAnswer:
    return service.ask(payload.question)


@router.post("/search")
def search(payload: RagQuestion, service: Service) -> list[RagSource]:
    return service.retrieve(payload.question) or []


@router.get("/conversations")
def list_conversations(service: Service) -> list[ConversationSummary]:
    return service.conversations.list()


@router.post("/conversations", status_code=201)
def create_conversation(service: Service) -> ConversationSummary:
    return service.conversations.create()


@router.get("/conversations/{conversation_id}")
def load_conversation(conversation_id: UUID, service: Service) -> ConversationDetail:
    return service.conversations.get(conversation_id)


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, service: Service) -> Response:
    service.conversations.delete(conversation_id)
    return Response(status_code=204)


@router.post("/conversations/{conversation_id}/chat")
def stream_answer(conversation_id: UUID, payload: RagQuestion, service: Service) -> StreamingResponse:
    conversation = service.conversations.get(conversation_id, limit=HISTORY_TURNS)
    return StreamingResponse(
        service.stream_turn(conversation, payload.question),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
