from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langchain_core.messages import HumanMessage
from langchain_core.runnables import history
from langchain_openai import ChatOpenAI
import os
from dotenv import load_dotenv

from langchain.tools import tool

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

agent = create_agent(
    model=llm,
    tools=tools,
    middleware=middleware
)


if __name__ == "__main__":
    history = []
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
        result = agent.invoke({"messages": history})
        print("Assistant : ", result["messages"][-1].content)
        history = result["messages"]
