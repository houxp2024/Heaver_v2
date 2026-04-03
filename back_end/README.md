# 聊天后端 (back_end)

FastAPI 服务，提供**流式对话**为主接口，并托管前端静态资源。

## 目录说明

- `app.py` — FastAPI 应用：路由、SSE 流式接口、静态文件挂载
- `chat_agent.py` — 封装 LangChain Agent（复用 `langchain_main` 逻辑），提供流式生成器

## 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 聊天页 `chat_ui/index.html` |
| POST | `/api/chat/stream` | **主接口** 流式对话，请求体 `{ "message": "用户输入", "history": [] }`，响应 `text/event-stream`（事件：`delta` / `tool_call` / `done` / `error`） |
| POST | `/api/chat` | 非流式对话，请求体同上，响应 `{ "reply": "完整回复" }` |

## 启动

在**项目根目录**执行（需已安装依赖并配置 `.env`）：

```bash
# 方式一
python run_chat_server.py

# 指定端口 / 开发重载
python run_chat_server.py --port 8080 --reload

# 方式二
python -m uvicorn back_end.app:app --host 0.0.0.0 --port 8000
```

浏览器访问：`http://127.0.0.1:8000`。
