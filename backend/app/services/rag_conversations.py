import json
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from app.core.exceptions import CustomException
from app.schemas.rag import ConversationDetail, ConversationSummary, ConversationTurn, RagAnswer
from app.services.rag_db import connect_rag_db


class ConversationStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        with closing(connect_rag_db(path)) as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS rag_conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    turn_count INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS rag_turns (
                    conversation_id TEXT NOT NULL REFERENCES rag_conversations(id) ON DELETE CASCADE,
                    position INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    sources TEXT NOT NULL,
                    PRIMARY KEY (conversation_id, position)
                );
            """)

    def create(self) -> ConversationSummary:
        conversation = ConversationSummary(
            id=uuid4(), title="新对话", updated_at=datetime.now(UTC).isoformat(), turn_count=0
        )
        with closing(connect_rag_db(self.path)) as connection, connection:
            connection.execute(
                "INSERT INTO rag_conversations (id, title, updated_at, turn_count) VALUES (?, ?, ?, ?)",
                (str(conversation.id), conversation.title, conversation.updated_at, conversation.turn_count),
            )
        return conversation

    def list(self) -> list[ConversationSummary]:
        with closing(connect_rag_db(self.path)) as connection:
            rows = connection.execute(
                "SELECT id, title, updated_at, turn_count FROM rag_conversations ORDER BY updated_at DESC, id"
            )
            return [ConversationSummary(**dict(row)) for row in rows]

    def get(self, conversation_id: UUID, limit: int = -1) -> ConversationDetail:
        with closing(connect_rag_db(self.path)) as connection, connection:
            connection.execute("BEGIN")
            summary = connection.execute(
                "SELECT id, title, updated_at, turn_count FROM rag_conversations WHERE id = ?",
                (str(conversation_id),),
            ).fetchone()
            if summary is None:
                raise CustomException("会话不存在。", status_code=404)

            rows = connection.execute(
                """
                SELECT position, question, answer, sources FROM rag_turns
                WHERE conversation_id = ? ORDER BY position DESC LIMIT ?
                """,
                (str(conversation_id), limit),
            ).fetchall()
        turns = [
            ConversationTurn(
                position=row["position"],
                question=row["question"],
                answer=row["answer"],
                sources=json.loads(row["sources"]),
            )
            for row in reversed(rows)
        ]
        return ConversationDetail(**dict(summary), turns=turns)

    def append(
        self, conversation_id: UUID, expected_turn_count: int, question: str, reply: RagAnswer
    ) -> ConversationTurn:
        turn = ConversationTurn(
            position=expected_turn_count + 1, question=question, answer=reply.answer, sources=reply.sources
        )
        title = " ".join(question.split())[:48]
        with closing(connect_rag_db(self.path)) as connection, connection:
            changed = connection.execute(
                """
                UPDATE rag_conversations SET
                    title = CASE WHEN turn_count = 0 THEN ? ELSE title END,
                    updated_at = ?, turn_count = turn_count + 1
                WHERE id = ? AND turn_count = ?
                """,
                (title, datetime.now(UTC).isoformat(), str(conversation_id), expected_turn_count),
            ).rowcount
            if changed == 0:
                exists = connection.execute(
                    "SELECT 1 FROM rag_conversations WHERE id = ?", (str(conversation_id),)
                ).fetchone()
                if exists is None:
                    raise CustomException("会话不存在。", status_code=404)
                raise CustomException("会话收到了新消息，请重新打开会话后再发送。", status_code=409)

            connection.execute(
                """
                INSERT INTO rag_turns (conversation_id, position, question, answer, sources)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(conversation_id), turn.position, question, reply.answer,
                    json.dumps([source.model_dump() for source in reply.sources], ensure_ascii=False),
                ),
            )
        return turn

    def delete(self, conversation_id: UUID) -> None:
        with closing(connect_rag_db(self.path)) as connection, connection:
            deleted = connection.execute(
                "DELETE FROM rag_conversations WHERE id = ?", (str(conversation_id),)
            ).rowcount
            if deleted == 0:
                raise CustomException("会话不存在。", status_code=404)
