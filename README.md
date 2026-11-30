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

FastAPI 后端已接入 AI 对话服务。Vue 3 页面支持对话、流式回答和会话历史。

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
