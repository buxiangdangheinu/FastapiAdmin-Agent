from collections.abc import AsyncIterator
from datetime import datetime, timezone
from functools import cached_property

from starlette.concurrency import run_in_threadpool

from app.ai.agent_factory import create_agent, model_name
from app.ai.demo import demo_events
from app.config.setting import Settings
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.schemas.chat import AgentInfo, ChatRequest, ChatResponse, ChatTurn
from app.services.conversations import ConversationStore


class AgentService:
    def __init__(self, settings: Settings, store: ConversationStore):
        self.settings = settings
        self.store = store

    def info(self) -> AgentInfo:
        provider = self.settings.AI_PROVIDER
        return AgentInfo(
            mode="demo" if provider == "demo" else "model",
            provider=provider,
            model=model_name(self.settings),
        )

    @cached_property
    def graph(self):
        return create_agent(self.settings)

    async def _model_events(
        self, turns: list[ChatTurn], question: str
    ) -> AsyncIterator[tuple[str, str]]:
        if self.settings.AI_PROVIDER == "demo":
            async for event in demo_events(turns, question):
                yield event
            return

        graph = self.graph
        from langchain_core.messages import AIMessage, ToolMessage

        messages = []
        for turn in turns:
            messages.extend((
                {"role": "user", "content": turn.question},
                {"role": "assistant", "content": turn.answer},
            ))
        messages.append({"role": "user", "content": question})
        async for mode, chunk in graph.astream(
            {"messages": messages},
            stream_mode=["messages", "updates"],
        ):
            if mode == "messages":
                message, _ = chunk
                if isinstance(message, AIMessage) and message.text:
                    yield "delta", str(message.text)
            elif mode == "updates" and isinstance(chunk, dict):
                for node in chunk.values():
                    if isinstance(node, dict):
                        for message in node.get("messages", []):
                            if isinstance(message, ToolMessage) and message.name:
                                yield "tool", message.name

    async def chat(self, request: ChatRequest) -> AsyncIterator[tuple[str, str | ChatResponse]]:
        history = None
        if request.conversation_id is not None:
            history = await run_in_threadpool(self.store.get, request.conversation_id)
        turns = history.turns[-12:] if history else []
        answer_parts: list[str] = []
        tools: list[str] = []
        try:
            async for event, text in self._model_events(turns, request.message):
                if event == "delta":
                    answer_parts.append(text)
                elif text not in tools:
                    tools.append(text)
                else:
                    continue
                yield event, text
        except CustomException:
            raise
        except Exception as error:
            logger.warning("Agent {} failed: {}", self.settings.AI_PROVIDER, type(error).__name__)
            raise CustomException("模型调用失败，请检查模型配置或稍后重试。", 502) from error

        answer = "".join(answer_parts).strip()
        if not answer:
            raise CustomException("模型没有返回可显示的内容。", 502)
        turn = ChatTurn(
            question=request.message,
            answer=answer,
            tools=tools,
            created_at=datetime.now(timezone.utc),
        )
        conversation = await run_in_threadpool(self.store.append, history, turn)
        yield "done", ChatResponse(conversation=conversation, turn=turn)
