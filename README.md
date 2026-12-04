# FastapiAdmin-Agent

FastapiAdmin-Agent 是面向团队知识查询与业务工具集成的多模型 AI 助手平台。用户可以在网页工作台查询日历和汇率，也可以导入制度、操作手册与产品资料，获得附有文档出处的回答。业务系统可以通过 FastAPI 接口接入对话和检索能力。

## 核心功能

| 功能 | 说明 |
| --- | --- |
| 多模型对话 | 通过服务端配置接入阿里云百炼、DeepSeek 或豆包。网页逐段展示回复，并支持在同一会话中继续追问。 |
| Agent 工具调用 | 在线对话可调用日历与汇率工具。配置高德 API 密钥后可查询天气。 |
| 知识库问答 | 导入 UTF-8 编码的 `.txt` 和 `.md` 文件，按语义相似度检索文档片段。回答附带命中的文件名和原文。 |
| 检索核对 | 「只检索资料」可查看命中的片段与相似度，便于核对资料覆盖范围。 |
| 会话历史 | 普通对话和知识库问答均支持流式响应与历史记录。知识库问答会结合当前会话的近期消息理解追问。 |

## 技术架构

| 模块 | 技术与职责 |
| --- | --- |
| [对话工作台](frontend/web) | Vue 3 和 Vite，提供会话列表、流式消息与知识库入口。 |
| [API 服务](backend/app/routers) | FastAPI 和 Pydantic，提供参数校验、接口文档与 NDJSON 流式响应。 |
| [模型与工具编排](backend/app/ai) | LangChain 和 LangGraph，负责在线模型接入与 Agent 工具调用。 |
| [知识库服务](backend/app/services/rag.py) | 文档分块、向量化、余弦相似度检索与基于来源的回答。知识库页面由 FastAPI 提供。 [页面代码](backend/app/static/rag/index.html) |
| [会话存储](backend/app/services) | SQLite，持久化会话、问答记录、知识库片段与向量。 |

## 部署与访问

准备 Python 3.12 或更高版本、`uv`、Node.js 20 或更高版本以及 npm。从仓库根目录打开 PowerShell，构建前端并启动后端。

```powershell
cd frontend/web
npm ci
npm run build
cd ../../backend
uv sync --locked
uv run --no-sync uvicorn main:app --host 127.0.0.1 --port 8001
```

| 入口 | 地址 |
| --- | --- |
| 智能助手 | [http://127.0.0.1:8001/chat/](http://127.0.0.1:8001/chat/) |
| 知识库问答 | [http://127.0.0.1:8001/rag](http://127.0.0.1:8001/rag) |
| 交互式 API 文档 | [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs) |

默认配置为 `AI_PROVIDER=demo`，可以在智能助手中查询日期和星期，并验证同一会话下的日期追问。

## 模型配置

在 `backend` 目录运行以下命令，从模板创建本地配置文件。 [配置模板](backend/env/.env.dev.example)

```powershell
if (!(Test-Path -LiteralPath env/.env.dev)) {
    Copy-Item -LiteralPath env/.env.dev.example -Destination env/.env.dev
}
```

### 智能助手

接入在线模型时，在 `backend` 安装 Agent 依赖，然后修改 `backend/env/.env.dev`。

```powershell
uv pip install -r requirements-agent.txt
```

| 配置 | 用途 |
| --- | --- |
| `AI_PROVIDER` | 选择 `aliyun`、`deepseek` 或 `doubao`。 |
| `AI_MODEL` | 指定服务端已开通的模型名称。 |
| `AI_API_KEY` | 在线模型密钥。百炼在此项为空时读取 `DASHSCOPE_API_KEY`。 |
| `AI_BASE_URL` | 覆盖模型提供方的默认 API 地址。 |
| `AMAP_API_KEY` | 启用高德天气查询工具。 |

### 知识库问答

知识库问答使用独立的模型配置。向量模型用于资料和问题的向量化，对话模型用于追问改写和答案生成。

| 配置 | 用途 |
| --- | --- |
| `RAG_API_KEY` | 知识库模型服务的 API 密钥。 |
| `RAG_BASE_URL` | OpenAI 兼容 API 根地址，包含 `/v1`。百炼的地址需与密钥所在地域一致。 |
| `RAG_CHAT_MODEL` | 支持流式输出的对话模型，默认 `qwen-plus`。 |
| `RAG_EMBEDDING_MODEL` | 文本向量模型，默认 `text-embedding-v4`。 |
| `RAG_TOP_K` | 每次检索最多返回的片段数，默认 `4`。 |
| `RAG_MIN_SIMILARITY` | 余弦相似度下限，默认 `0.45`。 |

修改配置后，重新运行启动 Uvicorn 的命令。选择百炼模型时，可查阅服务商的接口说明。 [向量接口](https://www.alibabacloud.com/help/en/model-studio/embedding-interfaces-compatible-with-openai) · [对话接口](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions)

## 知识库工作流程

1. **导入资料**。服务对文本分块、生成向量并写入 SQLite。同一索引中重复导入相同内容时复用已有记录。
2. **检索片段**。新问题或经上下文补全的追问先转为向量，再按余弦相似度选取达到阈值的前 `K` 个片段。
3. **生成答案**。服务将问题与命中片段交给问答模型，流式返回答案和来源。空库或检索无命中时，直接返回资料不足的提示。

可以导入一份 `报销制度.md`，写入一条提交截止日期和一组凭证要求。先问「什么时候提交差旅报销」，再追问「需要哪些凭证」。使用「只检索资料」核对文件名、片段与相似度。

资料导入时，文档片段会发送到配置的向量服务。检索和回答阶段分别向模型发送检索问题及生成答案所需的上下文。同一部署的知识库会话共用资料索引。切换向量模型或接口地址后，为新索引重新导入资料。

## API 接入

| 方法 | 接口 | 用途 |
| --- | --- | --- |
| `GET` | `/api/ai/info` | 查询当前通用对话模式、模型提供方和模型名称。 |
| `POST` | `/api/ai/chat` | 同步返回智能助手回答，请求字段为 `message`。 |
| `POST` | `/api/ai/chat/stream` | 流式返回工具调用、回答片段和保存后的问答。 |
| `GET` | `/api/ai/conversations`、`/api/ai/conversations/{conversation_id}` | 列出普通对话或读取某个会话的历史。 |
| `POST`、`GET` | `/api/rag/documents` | 导入 `filename` 和 `content`，或列出当前索引中的资料。 |
| `POST` | `/api/rag/search` | 接收 `question`，返回命中原文、文件名与相似度。 |
| `POST` | `/api/rag/chat` | 同步返回知识库回答和来源。 |
| `GET`、`POST` | `/api/rag/conversations` | 列出或创建知识库会话。 |
| `GET`、`DELETE` | `/api/rag/conversations/{conversation_id}` | 读取或删除指定知识库会话。 |
| `POST` | `/api/rag/conversations/{conversation_id}/chat` | 接收 `question`，在已有知识库会话中流式作答。 |

普通对话可通过 `conversation_id` 续接。流式接口使用 `application/x-ndjson`，智能助手的事件类型为 `tool`、`delta`、`done`，知识库会话的事件类型为 `sources`、`delta`、`done`。`done` 代表本轮问答已保存。流中错误通过 `error` 事件返回。

## 本地数据

| 数据 | 默认路径 | 路径配置 |
| --- | --- | --- |
| 智能助手会话 | `backend/data/chat.sqlite3` | `CHAT_DB_PATH` |
| 文档片段、向量与知识库会话 | `backend/data/rag.sqlite3` | `RAG_DB_PATH` |

## 第三方许可

日历、汇率及天气工具复用了 x-langchain 的实现，适用其 MIT 许可。 [许可证](backend/app/ai/LICENSE.x-langchain)
