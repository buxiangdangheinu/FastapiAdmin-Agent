# FastapiAdmin Learning

这是一个从零开发的 FastAPI + Vue 3 后台管理系统学习项目。

参考项目：FastapiAdmin。

## 学习目标

- 掌握 FastAPI 后端开发
- 掌握 Vue 3 前端开发
- 理解前后端接口通信
- 理解数据库、Redis、权限和任务系统
- 完成项目测试、构建和部署

## 当前阶段

FastAPI 后端已接入 AI 对话服务和知识库问答。两个入口都支持流式回答和会话历史。

## 运行智能助手

本地模式可以查询日期和星期，也支持「那第二天呢？」等日期追问。聊天页面通过 FastAPI 读取和保存会话，历史记录保存在 `backend/data/chat.sqlite3`。

从 GitHub 克隆源码后，在项目根目录打开 PowerShell，先构建 Vue 页面，再启动 FastAPI。

```powershell
cd frontend/web
npm ci
npm run build
cd ../../backend
uv sync --locked
uv run --no-sync uvicorn main:app --host 127.0.0.1 --port 8001
```

- [聊天页面](http://127.0.0.1:8001/chat/)
- [API 文档](http://127.0.0.1:8001/docs)

可以在 `/docs` 中调用 `POST /api/ai/chat`，传入 `{"message":"2026 年 12 月 1 日是星期几？"}`。响应中的 `conversation.id` 可作为下一次请求的 `conversation_id`。

Vue 页面使用 `POST /api/ai/chat/stream`，后端逐行发送 `tool`、`delta` 和 `done` 事件。发送 `done` 前会保存本轮问答。列表和详情由 `/api/ai/conversations` 提供。

## 接入在线模型

在 `backend` 安装 LangChain 相关依赖，并创建环境配置文件。

```powershell
uv pip install -r requirements-agent.txt
Copy-Item env/.env.dev.example env/.env.dev
```

在 `backend/env/.env.dev` 选择 `AI_PROVIDER=aliyun`、`deepseek` 或 `doubao`。用 `AI_MODEL` 指定模型，用 `AI_API_KEY` 或服务端环境变量配置密钥。百炼也支持读取 `DASHSCOPE_API_KEY` 环境变量。

例如，用已有的百炼密钥运行 `qwen3.8-max-0902` 时，可以设置以下两项，再启动后端。

```dotenv
AI_PROVIDER=aliyun
AI_MODEL=qwen3.8-max-0902
```

`AI_BASE_URL` 可覆盖模型提供方的默认地址。在线模式会向 LangChain Agent 注册日历和汇率工具。配置 `AMAP_API_KEY` 后会另外注册天气工具。

从 x-langchain 复用的日历、汇率和天气工具受 MIT 许可，许可见 `backend/app/ai/LICENSE.x-langchain`。

## 知识库问答

按上面的步骤启动 FastAPI，在智能助手侧栏点击「知识库问答」，也可以直接打开 [知识库问答](http://127.0.0.1:8001/rag)。

在 backend/env/.env.dev 里填写模型服务配置。

| 变量 | 用途 |
|---|---|
| RAG_API_KEY | 模型服务的 API Key。也可以通过系统环境变量提供。 |
| RAG_BASE_URL | OpenAI 兼容 API 根地址，含 /v1。使用百炼时，地址需和 API Key 所在地域一致。 |
| RAG_CHAT_MODEL | 用于追问改写与回答问题，需要支持流式输出。示例配置使用 qwen-plus。 |
| RAG_EMBEDDING_MODEL | 生成文档片段和问题向量的模型。示例配置使用 text-embedding-v4。 |
| RAG_TOP_K、RAG_MIN_SIMILARITY | 最多返回的片段数和余弦相似度下限，默认分别为 4 和 0.45。 |

百炼支持在 OpenAI 兼容接口中分别调用向量模型和问答模型。确认所选地域能调用两个模型。 [向量接口](https://www.alibabacloud.com/help/en/model-studio/embedding-interfaces-compatible-with-openai) · [问答接口](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions)

导入一份 UTF-8 的 .txt 或 .md 文件，例如在「课程安排.md」写入「北辰课程有 6 次练习，每次 35 分钟」。先问「北辰课程有几次练习？」，再问「那每次多久？」。服务用最近四轮同一会话的记录补全追问。回答逐段显示，结束后连同问题和原文出处一起保存。

点击「只检索资料」可以直接核对命中的文件、片段和相似度。这一步只调用向量接口，检索结果与会话记录独立。

| 接口 | 用途 |
|---|---|
| POST /api/rag/documents | 接收 filename 和 content，对资料分块并生成向量。同一内容重复提交时返回已有资料。 |
| GET /api/rag/documents | 列出当前向量模型索引中的资料。 |
| POST /api/rag/search | 接收 question，返回匹配的来源片段和相似度。 |
| POST /api/rag/chat | 接收 question，同步返回单轮回答和来源片段。 |
| GET、POST /api/rag/conversations | 列出或创建会话。 |
| GET、DELETE /api/rag/conversations/{id} | 读取或删除指定会话。 |
| POST /api/rag/conversations/{id}/chat | 接收 question，逐行返回 NDJSON 事件。 |

流事件依次提供 sources、delta 和 done。done 包含已经保存的本轮问答。流中发生错误时返回 error。上游使用支持流式 Chat Completions 的接口。 [百炼流式响应格式](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions)

文档片段、文件名、向量和历史会话保存在 backend/data/rag.sqlite3。导入时向量服务收到原始片段，提问时向量服务收到检索问题。命中的片段和问题一起交给问答模型。空库和没有达到相似度阈值的查询直接返回提示。本地会话共用同一个资料库。

可通过 RAG_DB_PATH 指定数据库文件。切换向量模型或服务地址后，需要为新的索引重新导入文档。
