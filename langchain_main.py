"""基于 LangChain 1.0 的 Skills 智能体 — 同步模式

使用方式:
    export OPENAI_API_KEY="sk-xxx"
    python langchain_main.py

    python langchain_main.py --provider anthropic
    python langchain_main.py --provider deepseek --model-id deepseek-chat
    python langchain_main.py --provider ollama --model-id llama3.1
"""

import argparse
import logging
import os
from pathlib import Path

from langchain.agents import create_agent
from langchain.tools import tool as lc_tool
from langchain_core.messages import HumanMessage, AIMessage

from agent_skills import discover_skills_from_dirs, generate_skills_prompt
from agent_skills.lc_tool import create_langchain_skill_tool, create_langchain_execute_mcp_skill_tool

from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

load_dotenv()

# ── Workspace 工作区配置 ──
_ROOT = Path(__file__).resolve().parent
_WORKSPACE_PATH = _ROOT / os.getenv("WORKSPACE_PATH", "./workspace")
_WORKSPACE_PATH = _WORKSPACE_PATH.resolve()

# 确保 workspace 目录存在
_WORKSPACE_PATH.mkdir(parents=True, exist_ok=True)
logger.info(f"Workspace 路径: {_WORKSPACE_PATH}")


# ── 内置辅助工具 ──

@lc_tool
def read_file(file_path: str) -> str:
    """Read the contents of a file.

    Args:
        file_path: Path to the file to read. If a relative path is provided,
                  it will be resolved relative to the workspace directory.
    """
    path = Path(file_path)
    # 相对路径解析到 workspace
    if not path.is_absolute():
        path = _WORKSPACE_PATH / path
    path = path.resolve()

    # 安全检查：确保路径在 workspace 内（防止目录遍历）
    try:
        path.relative_to(_WORKSPACE_PATH)
    except ValueError:
        return f"Error: Access denied. Path must be within workspace: {_WORKSPACE_PATH}"

    if not path.exists():
        return f"Error: File not found: {file_path} (resolved to: {path})"
    if path.stat().st_size > 10 * 1024 * 1024:
        return "Error: File exceeds 10MB limit"
    return path.read_text(encoding="utf-8")


@lc_tool
def run_command(command: str) -> str:
    """Execute a shell command and return its output.

    Args:
        command: The shell command to execute. Commands will be executed
                 in the workspace directory by default.
    """
    import subprocess
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True,
            text=True, timeout=60,
            cwd=str(_WORKSPACE_PATH)  # 在 workspace 目录下执行
        )
        output = result.stdout
        if result.returncode != 0:
            output += f"\n[stderr]: {result.stderr}"
            output += f"\n[exit code]: {result.returncode}"
        return output or "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out (60s limit)"
    except Exception as e:
        return f"Error: {e}"


# ── 模型初始化 ──

def get_model(provider: str = "openai", model_id: str = None, api_key: str = None):
    """LangChain 1.0 模型初始化

    方式一：使用 init_chat_model（推荐，自动路由 provider）
    方式二：直接实例化具体 provider 类（更精细控制）
    """

    # ── OpenAI ──
    if provider == "openai":
        from langchain_openai import AzureChatOpenAI, ChatOpenAI
        # return AzureChatOpenAI(
        #     model=os.getenv("AZURE_DEPLOYMENT_NAME"),
        #     api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        #     azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        #     api_version=os.getenv("AZURE_API_VERSION")
        # )

        llm = ChatOpenAI(
            model=os.getenv("QWEN_DEFAULT_MODEL"),
            base_url=os.getenv("OPENAI_BASE_URL"),
            api_key=os.getenv("MY_API_KEY"),
            streaming=True
        )
        logger.info(llm)

        return llm

    # ── DeepSeek / 任意 OpenAI 兼容 ──
    elif provider == "deepseek":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=model_id or "deepseek-chat",
            api_key=api_key or os.environ.get("DEEPSEEK_API_KEY"),
            base_url="https://api.deepseek.com/v1",
            temperature=0.7,
            max_tokens=4096,
        )

    # ── init_chat_model 通用方式 ──
    elif provider == "auto":
        from langchain.chat_models import init_chat_model
        return init_chat_model(
            model=model_id or "gpt-4o",
            temperature=0.7,
        )

    else:
        raise ValueError(
            f"不支持的 provider: {provider}\n"
            f"可选: openai, anthropic, bedrock, ollama, deepseek, auto"
        )


def main():
    parser = argparse.ArgumentParser(description="LangChain 1.0 Skills Agent")
    parser.add_argument(
        "--provider", default="openai",
        choices=["openai", "anthropic", "bedrock", "ollama", "deepseek", "auto"],
        help="模型提供商",
    )
    parser.add_argument("--model-id", default=None, help="模型 ID")
    parser.add_argument("--api-key", default=None, help="API Key")
    parser.add_argument(
        "--skills-base",
        default=".",
        help="Skill 根路径，将扫描其下 skills、mcp_skills 等目录（见 agent_skills.config.DEFAULT_SKILL_DIRS）",
    )
    args = parser.parse_args()

    # ── 1. 发现 Skills（多目录：skills + mcp_skills 等） ──
    skills_base = Path(args.skills_base).resolve()
    print(f"\n📂 扫描 Skills 根路径: {skills_base}")

    skills = discover_skills_from_dirs(skills_base)
    if not skills:
        print("⚠️  未发现任何 Skill，请检查 skills/ 与 mcp_skills/ 目录")
        return

    print(f"✅ 发现 {len(skills)} 个 Skill:")
    for s in skills:
        desc = (s.description or "")[:60]
        if len((s.description or "")) > 60:
            desc += "..."
        print(f"   📦 {s.name} — {desc}")

    # ── 2. 系统提示词 ──
    base_prompt = (
        "You are a helpful AI assistant with specialized skills.\n"
        "Use the `skill` tool to load skill instructions when relevant.\n"
        "Use `read_file` to read files and `run_command` to execute shell commands.\n"
        "When you need to use a tool, you must actually invoke it (call the tool); do not output tool names or JSON arguments as plain text in your response."
    )
    skills_prompt = generate_skills_prompt(skills)
    system_prompt = f"{base_prompt}\n\n{skills_prompt}"

    # ── 3. 工具 ──
    skill_tool = create_langchain_skill_tool(skills, skills_base)
    tools = [skill_tool, read_file, run_command]

    # 存在 MCP 技能时注册 execute_mcp_skill，mcp_config 固定为项目根下 mcp_config.json
    mcp_config_path = skills_base / "mcp_config.json"
    if any((getattr(s, "source", None) or "").strip().lower() == "mcp" for s in skills):
        execute_mcp_skill_tool = create_langchain_execute_mcp_skill_tool(skills, mcp_config_path)
        tools.append(execute_mcp_skill_tool)
        logger.info("已注册 execute_mcp_skill 工具（MCP 技能可用）")

    # ── 4. 创建 Agent（LangChain 1.0 create_agent） ──
    model = get_model(args.provider, args.model_id, args.api_key)

    logger.info(f"已初始化模型: {model}")

    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
    )

    print(f"\n🤖 Agent 已就绪（LangChain 1.0 / {args.provider}）")
    print("💡 输入 'quit' 退出\n")

    # ── 5. 交互循环 ──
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

        messages.append(HumanMessage(content=user_input))

        result = agent.invoke({"messages": messages})

        # 提取 AI 回复：取最后一条无 tool_calls 的 AIMessage 作为最终回答；否则取最后一条消息的 content
        response_messages = result.get("messages", [])
        if response_messages:
            final_content = None
            for msg in reversed(response_messages):
                if isinstance(msg, AIMessage) and getattr(msg, "content", None):
                    # 若该条还有未执行的 tool_calls，说明不是最终回答，继续往前找
                    tool_calls = getattr(msg, "tool_calls", None) or []
                    if not tool_calls:
                        final_content = msg.content
                        break
            if final_content is None:
                last_msg = response_messages[-1]
                final_content = getattr(last_msg, "content", None) or str(last_msg)
            if final_content:
                print(f"\nAssistant > {final_content}")
            # 保留完整对话历史（LangGraph 返回的已是规范 Message 类型）
            messages = response_messages

        print(f"\n{'─' * 60}\n")


if __name__ == "__main__":
    main()
