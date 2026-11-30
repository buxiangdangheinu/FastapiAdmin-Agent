import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

from app.core.exceptions import CustomException
from app.schemas.chat import ChatTurn, ConversationHistory, ConversationSummary


class ConversationStore:
    def __init__(self, path: Path):
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    version INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chat_turns (
                    conversation_id TEXT NOT NULL REFERENCES conversations(id),
                    position INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    tools TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (conversation_id, position)
                );
            """)

    def list_conversations(self) -> list[ConversationSummary]:
        with closing(self._connect()) as connection:
            rows = connection.execute("""
                SELECT id, title, updated_at
                FROM conversations ORDER BY updated_at DESC, id
            """).fetchall()
        return [ConversationSummary.model_validate(dict(row)) for row in rows]

    def get(self, conversation_id: UUID) -> ConversationHistory:
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            conversation = connection.execute("""
                SELECT id, title, updated_at FROM conversations WHERE id = ?
            """, (str(conversation_id),)).fetchone()
            if conversation is None:
                raise CustomException("没有找到这段对话。", 404)
            rows = connection.execute("""
                SELECT question, answer, tools, created_at FROM chat_turns
                WHERE conversation_id = ? ORDER BY position
            """, (str(conversation_id),)).fetchall()

        turns = [
            ChatTurn(
                question=row["question"],
                answer=row["answer"],
                tools=json.loads(row["tools"]),
                created_at=row["created_at"],
            )
            for row in rows
        ]
        return ConversationHistory(**dict(conversation), turns=turns)

    def append(self, history: ConversationHistory | None, turn: ChatTurn) -> ConversationSummary:
        updated_at = turn.created_at.isoformat()
        with closing(self._connect()) as connection, connection:
            if history is None:
                conversation_id = uuid4()
                title = " ".join(turn.question.split())
                if len(title) > 48:
                    title = title[:47] + "…"
                position = 1
                connection.execute("""
                    INSERT INTO conversations (id, title, updated_at, version) VALUES (?, ?, ?, 1)
                """, (str(conversation_id), title, updated_at))
            else:
                conversation_id = history.id
                title = history.title
                position = len(history.turns) + 1
                update = connection.execute("""
                    UPDATE conversations SET updated_at = ?, version = ?
                    WHERE id = ? AND version = ?
                """, (updated_at, position, str(conversation_id), position - 1))
                if update.rowcount != 1:
                    raise CustomException("这段对话已有新消息，请刷新后再发送。", 409)

            connection.execute("""
                INSERT INTO chat_turns
                (conversation_id, position, question, answer, tools, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                str(conversation_id), position, turn.question, turn.answer,
                json.dumps(turn.tools, ensure_ascii=False), updated_at,
            ))

        return ConversationSummary(id=conversation_id, title=title, updated_at=turn.created_at)
