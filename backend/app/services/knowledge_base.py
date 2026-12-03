import math
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from struct import Struct, pack

from app.core.exceptions import CustomException
from app.schemas.rag import DocumentImport, KnowledgeDocument
from app.services.rag_db import connect_rag_db


DIMENSION_ERROR = "模型返回的向量维度与知识库不一致。请恢复原模型配置或换用新的知识库文件。"


@dataclass(frozen=True)
class Match:
    filename: str
    chunk: int
    text: str
    similarity: float


class KnowledgeBase:
    def __init__(self, path: Path, index_key: str) -> None:
        self.path = path
        self.index_key = index_key
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(connect_rag_db(self.path)) as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS rag_documents (
                    id INTEGER PRIMARY KEY,
                    index_key TEXT NOT NULL,
                    digest TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    UNIQUE (index_key, digest)
                );
                CREATE TABLE IF NOT EXISTS rag_chunks (
                    document_id INTEGER NOT NULL REFERENCES rag_documents(id) ON DELETE CASCADE,
                    position INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    PRIMARY KEY (document_id, position)
                );
            """)

    def list_documents(self) -> list[KnowledgeDocument]:
        with closing(connect_rag_db(self.path)) as connection:
            rows = connection.execute(
                "SELECT id, filename, chunk_count FROM rag_documents WHERE index_key = ? ORDER BY id DESC",
                (self.index_key,),
            )
            return [KnowledgeDocument(**dict(row)) for row in rows]

    def has_documents(self) -> bool:
        with closing(connect_rag_db(self.path)) as connection:
            return connection.execute(
                "SELECT 1 FROM rag_documents WHERE index_key = ? LIMIT 1",
                (self.index_key,),
            ).fetchone() is not None

    def find_document(self, digest: str) -> KnowledgeDocument | None:
        with closing(connect_rag_db(self.path)) as connection:
            row = connection.execute(
                "SELECT id, filename, chunk_count FROM rag_documents WHERE index_key = ? AND digest = ?",
                (self.index_key, digest),
            ).fetchone()
        return KnowledgeDocument(**dict(row)) if row is not None else None

    def add_document(
        self, digest: str, filename: str, chunks: list[str], embeddings: list[tuple[float, ...]]
    ) -> DocumentImport:
        with closing(connect_rag_db(self.path)) as connection, connection:
            row = connection.execute(
                """
                INSERT INTO rag_documents (index_key, digest, filename, chunk_count)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (index_key, digest) DO NOTHING
                RETURNING id, filename, chunk_count
                """,
                (self.index_key, digest, filename, len(chunks)),
            ).fetchone()
            if row is None:
                # Another request may have imported this content while embeddings were in flight.
                row = connection.execute(
                    "SELECT id, filename, chunk_count FROM rag_documents WHERE index_key = ? AND digest = ?",
                    (self.index_key, digest),
                ).fetchone()
                return DocumentImport(document=KnowledgeDocument(**dict(row)), duplicate=True)

            existing = connection.execute(
                """
                SELECT length(c.embedding) AS vector_size
                FROM rag_documents d JOIN rag_chunks c ON c.document_id = d.id
                WHERE d.index_key = ? LIMIT 1
                """,
                (self.index_key,),
            ).fetchone()
            if existing is not None and existing["vector_size"] != len(embeddings[0]) * 4:
                raise CustomException(DIMENSION_ERROR, status_code=502)

            connection.executemany(
                "INSERT INTO rag_chunks (document_id, position, text, embedding) VALUES (?, ?, ?, ?)",
                (
                    (row["id"], position, text, pack(f"<{len(vector)}f", *vector))
                    for position, (text, vector) in enumerate(zip(chunks, embeddings, strict=True), start=1)
                ),
            )
            return DocumentImport(document=KnowledgeDocument(**dict(row)), duplicate=False)

    def search(self, query: tuple[float, ...], limit: int, minimum: float) -> list[Match]:
        vector_format = Struct(f"<{len(query)}f")
        matches = []
        with closing(connect_rag_db(self.path)) as connection:
            rows = connection.execute(
                """
                SELECT d.filename, c.position, c.text, c.embedding
                FROM rag_documents d JOIN rag_chunks c ON c.document_id = d.id
                WHERE d.index_key = ?
                ORDER BY d.id, c.position
                """,
                (self.index_key,),
            )
            for row in rows:
                if len(row["embedding"]) != vector_format.size:
                    raise CustomException(DIMENSION_ERROR, status_code=502)
                similarity = math.sumprod(query, vector_format.unpack(row["embedding"]))
                if similarity >= minimum:
                    matches.append(Match(row["filename"], row["position"], row["text"], min(similarity, 1.0)))
        return sorted(matches, key=lambda match: match.similarity, reverse=True)[:limit]
