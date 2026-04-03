"""基于 LangChain 1.0 的 Skills 智能体 — Agent-as-Tool 隔离模式

每个 Skill 在独立子 Agent 中执行。

使用方式:
    export OPENAI_API_KEY="sk-xxx"
    python langchain_main_agent_tool.py
"""

import argparse
import logging
import os
from pathlib import Path

from langchain.agents import create_agent

from agent_skills import discover_skills, generate_skills_prompt
from agent_skills.lc_tool import create_langchain_skill_agent_tool
from langchain_main import read_file, run_command, get_model

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")


def main():
    parser = argparse.ArgumentParser(description="LangChain 1.0 Skills Agent (Agent-as-Tool)")
    parser.add_argument("--provider", default="openai",
                        choices=["openai", "anthropic", "bedrock", "ollama", "deepseek", "auto"])
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--sub-provider", default=None, help="子 Agent 模型提供商（默认同主 Agent）")
    parser.add_argument("--sub-model-id", default=None, help="子 Agent 模型 ID（可用更便宜的模型）")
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

    # 模型
    main_model = get_model(args.provider, args.model_id, args.api_key)
    sub_model = get_model(
        args.sub_provider or args.provider,
        args.sub_model_id or args.model_id,
        args.api_key,
    )

    # 构建 use_skill 工具
    base_prompt = (
        "You are a helpful AI assistant with specialized skills.\n"
        "Use the `use_skill` tool to execute skills in isolated sub-agents.\n"
        "Each skill runs independently with its own context."
    )
    system_prompt = f"{base_prompt}\n\n{generate_skills_prompt(skills)}"

    meta_tool = create_langchain_skill_agent_tool(
        skills=skills,
        skills_dir=skills_dir,
        model=sub_model,
        additional_tools=[read_file, run_command],
    )

    agent = create_agent(
        model=main_model,
        tools=[meta_tool],
        system_prompt=system_prompt,
    )

    print(f"\n🤖 Agent 已就绪（Agent-as-Tool 隔离模式 / {args.provider}）")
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

        result = agent.invoke({"messages": messages})

        response_messages = result.get("messages", [])
        if response_messages:
            last_msg = response_messages[-1]
            if hasattr(last_msg, "content") and last_msg.content:
                print(f"\nAssistant > {last_msg.content}")
            messages = response_messages

        print(f"\n{'─' * 60}\n")


if __name__ == "__main__":
    main()
