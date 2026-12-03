import json
import math
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from http.client import HTTPException, HTTPResponse
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config.setting import Settings
from app.core.exceptions import CustomException


EMBEDDING_BATCH_SIZE = 8


def _sse_payloads(lines: Iterable[bytes]) -> Iterator[bytes]:
    fields: list[bytes] = []
    for line in lines:
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            fields.append(line[5:].removeprefix(b" "))
        elif not line and fields:
            yield b"\n".join(fields)
            fields.clear()
    if fields:
        yield b"\n".join(fields)


class RagModelClient:
    def __init__(self, config: Settings) -> None:
        self.config = config
        self.base_url = str(config.RAG_BASE_URL).rstrip("/")

    def embed(self, texts: list[str]) -> list[tuple[float, ...]]:
        vectors = []
        for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
            batch = texts[start:start + EMBEDDING_BATCH_SIZE]
            result = self._post("embeddings", {"model": self.config.RAG_EMBEDDING_MODEL, "input": batch})
            try:
                items = sorted(result["data"], key=lambda item: item["index"])
                if [item["index"] for item in items] != list(range(len(batch))):
                    raise ValueError("Unexpected embedding indices")
                for item in items:
                    embedding = item["embedding"]
                    if not isinstance(embedding, list):
                        raise ValueError("Unexpected embedding format")
                    vector = tuple(float(value) for value in embedding)
                    norm = math.hypot(*vector)
                    if not math.isfinite(norm) or norm == 0 or (vectors and len(vector) != len(vectors[0])):
                        raise ValueError("Invalid embedding")
                    vectors.append(tuple(value / norm for value in vector))
            except (KeyError, TypeError, ValueError, OverflowError) as error:
                raise CustomException("向量模型返回的数据无效。", status_code=502) from error
        return vectors

    def _chat_payload(self, system_prompt: str, user_prompt: str, max_tokens: int) -> dict:
        return {
            "model": self.config.RAG_CHAT_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
        }

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 1_200) -> str:
        result = self._post("chat/completions", self._chat_payload(system_prompt, user_prompt, max_tokens))
        try:
            content = result["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty completion")
        except (IndexError, KeyError, TypeError, ValueError) as error:
            raise CustomException("问答模型没有返回可用的答案。", status_code=502) from error
        return content.strip()

    def stream(self, system_prompt: str, user_prompt: str) -> Iterator[str]:
        payload = self._chat_payload(system_prompt, user_prompt, 1_200)
        payload["stream"] = True
        received_text = False
        with self._open("chat/completions", payload) as response:
            for frame in _sse_payloads(response):
                if frame.strip() == b"[DONE]":
                    if received_text:
                        return
                    break
                try:
                    choices = json.loads(frame)["choices"]
                    if not choices:
                        continue
                    if choices[0].get("finish_reason") == "content_filter":
                        raise CustomException("模型服务中止了本次回答。", status_code=502)
                    content = choices[0]["delta"].get("content")
                    if content is not None and not isinstance(content, str):
                        raise ValueError("Unexpected stream content")
                except (AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
                    raise CustomException("模型服务返回了无法读取的回答片段。", status_code=502) from error
                if content:
                    received_text = received_text or bool(content.strip())
                    yield content
        raise CustomException("模型服务没有返回完整回答。", status_code=502)

    def _post(self, endpoint: str, payload: dict) -> dict:
        with self._open(endpoint, payload) as response:
            result = json.load(response)
        if not isinstance(result, dict):
            raise CustomException("模型服务返回的数据无法读取。", status_code=502)
        return result

    @contextmanager
    def _open(self, endpoint: str, payload: dict) -> Iterator[HTTPResponse]:
        key = self.config.RAG_API_KEY.get_secret_value().strip()
        if not key:
            raise CustomException("请先在后端配置 RAG_API_KEY。", status_code=503)
        request = Request(
            f"{self.base_url}/{endpoint}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Accept": "text/event-stream" if payload.get("stream") else "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=45) as response:
                yield response
        except HTTPError as error:
            error.close()
            raise CustomException(f"模型服务请求失败（HTTP {error.code}）。", status_code=502) from error
        except TimeoutError as error:
            raise CustomException("模型服务响应超时。", status_code=504) from error
        except (OSError, HTTPException) as error:
            if isinstance(error, URLError) and isinstance(error.reason, TimeoutError):
                raise CustomException("模型服务响应超时。", status_code=504) from error
            raise CustomException("暂时无法连接模型服务。", status_code=502) from error
        except ValueError as error:
            raise CustomException("模型服务返回的数据无法读取。", status_code=502) from error
