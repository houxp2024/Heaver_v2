from langchain.agents import create_agent
from langchain.agents.middleware import (
    SummarizationMiddleware,
    HumanInTheLoopMiddleware,
)
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
import os
from dotenv import load_dotenv
from langchain.tools import tool

load_dotenv()

llm = ChatOpenAI(
    model=os.getenv("QWEN_DEFAULT_MODEL"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    api_key=os.getenv("MY_API_KEY"),
)


@tool
def your_weather_tool(location: str) -> str:
    """Get the weather in a given location."""
    return f"Weather in {location} is sunny with a temperature of 25°C."


agent = create_agent(
    model=llm,
    tools=[your_weather_tool],
    middleware=[
        SummarizationMiddleware(
            model=llm,
            trigger=("tokens", 4000),
            keep=("messages", 20),
        ),
        HumanInTheLoopMiddleware(
            interrupt_on={
                "your_weather_tool": {
                    "allowed_decisions": ["approve", "reject"],
                },
            },
        ),
    ],
    checkpointer=InMemorySaver(),
)


if __name__ == "__main__":
    config = {"configurable": {"thread_id": "simple-hitl"}}
    history = []

    while True:
        try:
            user_input = input("You : ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见！")
            break

        if not user_input or user_input.lower() in ("quit", "exit", "q"):
            print("👋 再见！")
            break

        result = agent.invoke(
            {"messages": history + [HumanMessage(content=user_input)]},
            config=config,
            version="v2",
        )

        # 如果有中断，简单审批
        while result.interrupts:
            intr = result.interrupts[0].value
            action = intr["action_requests"][0]
            print(f"\n⚠️  Agent 想调用: {action['name']}({action['description']})")
            choice = input("批准? (y/n): ").strip().lower()

            if choice == "y":
                decision = [{"type": "approve"}]
            else:
                reason = input("拒绝原因: ").strip()
                decision = [{"type": "reject", "message": reason or "用户拒绝"}]

            result = agent.invoke(
                Command(resume={"decisions": decision}),
                config=config,
                version="v2",
            )

        print(f"Assistant : {result.value['messages'][-1].content}")
        history = result.value["messages"]
