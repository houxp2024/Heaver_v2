"""基于 LangChain 1.0 的 Skills 智能体 — 流式输出

使用方式:
    export OPENAI_API_KEY="sk-xxx"
    python langchain_main_stream.py
"""

import argparse
import logging
import os
from pathlib import Path

from langchain.agents import create_agent
from langchain.messages import AIMessage, HumanMessage

from agent_skills import discover_skills, generate_skills_prompt
from agent_skills.lc_tool import create_langchain_skill_tool

# 复用 langchain_main 中的工具和模型
from langchain_main import read_file, run_command, get_model

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")


def main():
    parser = argparse.ArgumentParser(description="LangChain 1.0 Skills Agent (Stream)")
    parser.add_argument("--provider", default="openai",
                        choices=["openai", "anthropic", "bedrock", "ollama", "deepseek", "auto"])
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--skills-dir", default="./skills")
    args = parser.parse_args()

    # 发现 Skills
    skills_dir = Path(args.skills_dir).resolve()
    skills = discover_skills(skills_dir)
    if not skills:
        print("⚠️  未发现任何 Skill")
        return
    print(f"✅ 发现 {len(skills)} 个 Skill: {', '.join(s.name for s in skills)}")

    # 构建 Agent
    base_prompt = (
        "You are a helpful AI assistant with specialized skills.\n"
        "Use the `skill` tool to load instructions when relevant."
    )
    system_prompt = f"{base_prompt}\n\n{generate_skills_prompt(skills)}"
    skill_tool = create_langchain_skill_tool(skills, skills_dir)

    model = get_model(args.provider, args.model_id, args.api_key)
    agent = create_agent(
        model=model,
        tools=[skill_tool, read_file, run_command],
        system_prompt=system_prompt,
    )

    print(f"\n🤖 Agent 已就绪（流式模式 / {args.provider}）")
    print("💡 输入 'quit' 退出\n")

    messages = []

    while True:
        try:
            user_input = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见！")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("👋 再见！")
            break

        messages.append({"role": "user", "content": user_input})

        print("\nAssistant > ", end="", flush=True)

        # LangChain 1.0 stream（stream_mode="values" 返回每一步的完整 state）
        last_content = ""
        for chunk in agent.stream(
            {"messages": messages},
            stream_mode="values",
        ):
            latest_message = chunk["messages"][-1]

            if isinstance(latest_message, AIMessage):
                new_content = latest_message.content or ""
                # 增量输出
                if new_content.startswith(last_content):
                    delta = new_content[len(last_content):]
                else:
                    delta = new_content
                if delta:
                    print(delta, end="", flush=True)
                last_content = new_content

                # 显示工具调用
                if latest_message.tool_calls:
                    for tc in latest_message.tool_calls:
                        print(f"\n  🔧 [{tc['name']}({tc['args']})]", end="", flush=True)

        # 更新对话历史为最终 state
        messages = chunk["messages"]
        print(f"\n{'─' * 60}\n")


if __name__ == "__main__":
    main()
