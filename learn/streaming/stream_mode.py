import os
from dotenv import load_dotenv

from langchain.agents import create_agent
from langchain_core.messages import AIMessageChunk
from langchain_openai import ChatOpenAI

load_dotenv()


def get_weather(city: str) -> str:
    """Get weather for a given city."""

    return f"It's always sunny in {city}!"


llm = ChatOpenAI(
    model=os.getenv("QWEN_DEFAULT_MODEL"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("MY_API_KEY")
)

agent = create_agent(
    model=llm,
    tools=[get_weather],
)


# 使用 stream_mode="messages" 获取逐字 token
# for chunk in agent.stream(
#         {"messages": [{"role": "user", "content": "输出《过秦论》"}]},
#         stream_mode="messages",
#         version="v2",  # 推荐使用 v2 格式
# ):
#     if chunk["type"] == "messages":
#         token, metadata = chunk["data"]
#         # 过滤出纯文本内容，逐字打印
#         if token.content:
#             print(token.content, end="", flush=True)

# for chunk in agent.stream(
#         {"messages": [{"role": "user", "content": "输出《过秦论》"}]},
#         stream_mode="updates",
#         version="v2",
# ):
#     if chunk["type"] == "updates":
#         for step, data in chunk["data"].items():
#             print(f"step: {step}")
#             print(f"content: {data['messages'][-1].content_blocks}")
#
# for chunk in agent.stream(
#         {"messages": [{"role": "user", "content": "北京今天天气如何？"}]},
#         stream_mode=["messages", "updates"],  # 同时启用两种模式
#         version="v2",
# ):
#     if chunk["type"] == "messages":
#         # 逐字输出 token
#         token, metadata = chunk["data"]
#         if isinstance(token, AIMessageChunk) and token.content:
#             print(token.content, end="", flush=True)
#     elif chunk["type"] == "updates":
#         # 打印步骤进度
#         for step, data in chunk["data"].items():
#             print(f"\n[步骤: {step}]")
