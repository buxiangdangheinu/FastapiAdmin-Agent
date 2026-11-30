import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.core.exceptions import CustomException
from app.core.logger import logger
from app.schemas.chat import (
    AgentInfo,
    ChatRequest,
    ChatResponse,
    ConversationHistory,
    ConversationSummary,
)
from app.services.agent_service import AgentService


router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/info")
def info(request: Request) -> AgentInfo:
    return request.app.state.agent_service.info()


@router.get("/conversations")
def conversations(request: Request) -> list[ConversationSummary]:
    return request.app.state.agent_service.store.list_conversations()


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: UUID, request: Request) -> ConversationHistory:
    return request.app.state.agent_service.store.get(conversation_id)


@router.post("/chat")
async def chat(data: ChatRequest, request: Request) -> ChatResponse:
    service: AgentService = request.app.state.agent_service
    async for _, payload in service.chat(data):
        if isinstance(payload, ChatResponse):
            return payload
    raise CustomException("对话没有完成，请重试。", 502)


@router.post("/chat/stream")
async def stream_chat(data: ChatRequest, request: Request) -> StreamingResponse:
    service: AgentService = request.app.state.agent_service

    async def stream() -> AsyncIterator[str]:
        try:
            async for event, payload in service.chat(data):
                value = payload.model_dump(mode="json") if isinstance(payload, ChatResponse) else payload
                yield json.dumps({"type": event, "data": value}, ensure_ascii=False) + "\n"
        except CustomException as error:
            yield json.dumps({
                "type": "error",
                "data": error.message,
                "status": error.status_code,
            }, ensure_ascii=False) + "\n"
        except Exception as error:
            logger.error("Failed to stream a chat turn: {}", type(error).__name__)
            yield json.dumps({
                "type": "error",
                "data": "对话保存失败，请稍后重试。",
                "status": 500,
            }, ensure_ascii=False) + "\n"

    return StreamingResponse(
        stream(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
