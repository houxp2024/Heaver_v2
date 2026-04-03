import asyncio
import logging
from langchain.agents.middleware import SummarizationMiddleware
from langchain_core.messages import HumanMessage
from langchain_core.runnables import history
from langchain.agents import create_agent
from langgraph.checkpoint.postgres import PostgresSaver
from langchain_openai import ChatOpenAI
import os
from dotenv import load_dotenv

from langchain.tools import tool
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

load_dotenv()

llm = ChatOpenAI(
    model=os.getenv("QWEN_DEFAULT_MODEL"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("MY_API_KEY")
)


@tool
def your_weather_tool(location: str) -> str:
    """Get the weather in a given location
    Args:
        location (str): The location to check the weather for.

    Returns:
        str: The weather in the given location.
    """

    return f"Weather in {location} is sunny with a temperature of 25°C."


tools = [your_weather_tool]

summarizer = SummarizationMiddleware(
    model=llm,
    trigger=("tokens", 4000),
    keep=("messages", 20),
)

middleware = [summarizer]

POSTGRES_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", 5432)),
    "user": os.getenv("POSTGRES_USER", "postgres"),
    "password": os.getenv("POSTGRES_PASSWORD", ""),
    "database": os.getenv("POSTGRES_DB", "code-os"),
}

# db_url = "postgresql://pgm-wz92855shaa66y30.pg.rds.aliyuncs.com:5432/code-os"
db_url = "postgresql://{}:{}@{}:{}/{}".format(
    POSTGRES_CONFIG["user"],
    POSTGRES_CONFIG["password"],
    POSTGRES_CONFIG["host"],
    POSTGRES_CONFIG["port"],
    POSTGRES_CONFIG["database"],
)

logging.basicConfig(level=logging.INFO)
logging.info(f"DB_URL: {db_url}")


def main():
    with PostgresSaver.from_conn_string(db_url) as checkpointer:
        checkpointer.setup()

        agent = create_agent(
            model=llm,
            tools=tools,
            middleware=middleware,
            checkpointer=checkpointer
        )

        history = []
        config = {"configurable": {"thread_id": "1"}}

        while True:
            try:
                user_input = input("You : ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n👋 再见！")
                break

            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                print("👋 再见！")
                break

            history.append(HumanMessage(content=user_input))
            # ✅ 同步调用，没问题
            result = agent.invoke({"messages": history}, config)
            print("Assistant : ", result["messages"][-1].content)
            history = result["messages"]


if __name__ == "__main__":
    main()
