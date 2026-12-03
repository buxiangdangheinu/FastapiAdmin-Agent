from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool
from app.config.setting import settings
from app.core.logger import logger
from app.services.agent_service import AgentService
from app.services.conversations import ConversationStore
from app.services.rag import RagService

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    store = ConversationStore(settings.CHAT_DB_PATH)
    await run_in_threadpool(store.initialize)
    app.state.agent_service = AgentService(settings, store)
    app.state.rag = await run_in_threadpool(RagService, settings)
    app.state.ready = True
    logger.info("Application startup: resources initialized")

    yield

    app.state.ready = False
    logger.info("Application shutdown: resources released")
