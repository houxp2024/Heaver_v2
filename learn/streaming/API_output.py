import os

import uvicorn
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from langchain.chat_models import init_chat_model
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

app = FastAPI()

# 用 init_chat_model 初始化，格式为 "provider:model_name"
# model = init_chat_model(
#     "openai:gpt-4.1",
#     temperature=0.7,
#     max_tokens=1000,
# )

model = ChatOpenAI(
    model=os.getenv("QWEN_DEFAULT_MODEL"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("MY_API_KEY")
)


from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from typing import List


# 用 Pydantic 定义请求体结构
class Message(BaseModel):
    role: str   # "user" | "assistant" | "system"
    content: str

class ChatRequest(BaseModel):
    messages: List[Message]  # 前端维护完整的对话历史并传入

async def chat_token_generator(messages: list):
    """直接用消息列表流式调用，无需 PromptTemplate 或 Memory 对象"""
    # 将 Pydantic 对象转成字典列表
    message_dicts = [{"role": m.role, "content": m.content} for m in messages]
    # 自动注入 system 消息（也可以由前端在 messages 中传入）
    if not any(m["role"] == "system" for m in message_dicts):
        message_dicts.insert(0, {
            "role": "system",
            "content": "你是一个有帮助的中文助手。"
        })
    async for chunk in model.astream(message_dicts):
        if chunk.content:
            yield f"data: {chunk.content}\n\n"
    # 发送结束信号
    yield "data: [DONE]\n\n"

@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    return StreamingResponse(
        chat_token_generator(request.messages),
        media_type="text/event-stream"
    )


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)