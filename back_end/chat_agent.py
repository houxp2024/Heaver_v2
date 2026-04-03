"""
聊天 Agent 封装：复用 langchain_main 的 Agent 构建逻辑，提供流式输出生成器。
供 back_end.app 的流式接口使用。
"""

import json
import logging
import sys
from pathlib import Path

# 保证从项目根可导入 langchain_main（无论当前工作目录）
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from typing import Any, Generator, List, Optional

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from agent_skills import discover_skills_from_dirs, generate_skills_prompt
from agent_skills.lc_tool import create_langchain_skill_tool, create_langchain_execute_mcp_skill_tool

# 从项目根 langchain_main 复用，同时获取 workspace 路径
from langchain_main import get_model, read_file, run_command, _WORKSPACE_PATH

logger = logging.getLogger(__name__)

# 全局 Agent 实例（懒加载）
_agent = None
_agent_skills_base: Optional[Path] = None


def _build_agent(skills_base: Path, provider: str = "openai", model_id: Optional[str] = None, api_key: Optional[str] = None):
    """构建 LangChain Agent，与 langchain_main.main() 逻辑一致。"""
    skills = discover_skills_from_dirs(skills_base)
    if not skills:
        raise ValueError("未发现任何 Skill，请检查 skills/ 与 mcp_skills/ 目录")

    base_prompt = (
        "You are a helpful AI assistant with specialized skills.\n"
        "Use the `skill` tool to load skill instructions when relevant.\n"
        "Use `read_file` to read files and `run_command` to execute shell commands.\n"
        "When you need to use a tool, you must actually invoke it (call the tool); do not output tool names or JSON arguments as plain text in your response.\n"
        "\n"
        f"IMPORTANT: All file operations are performed in the workspace directory: {_WORKSPACE_PATH}\n"
        "When creating files, use relative paths like 'output.xlsx' or 'reports/data.pdf'.\n"
        "When reading files, assume they are in the workspace unless you specify an absolute path.\n"
        "The workspace is the default location for all file operations."
    )
    skills_prompt = generate_skills_prompt(skills)
    system_prompt = f"{base_prompt}\n\n{skills_prompt}"

    skill_tool = create_langchain_skill_tool(skills, skills_base)
    tools: List[Any] = [skill_tool, read_file, run_command]

    mcp_config_path = skills_base / "mcp_config.json"
    if any((getattr(s, "source", None) or "").strip().lower() == "mcp" for s in skills):
        execute_mcp_skill_tool = create_langchain_execute_mcp_skill_tool(skills, mcp_config_path)
        tools.append(execute_mcp_skill_tool)
        logger.info("已注册 execute_mcp_skill 工具（MCP 技能可用）")

    model = get_model(provider, model_id, api_key)
    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
    )
    return agent


def get_agent(skills_base: Optional[Path] = None, provider: str = "openai", model_id: Optional[str] = None, api_key: Optional[str] = None):
    """获取（或创建并缓存）Agent。skills_base 默认为当前工作目录。"""
    global _agent, _agent_skills_base
    base = Path(skills_base or ".").resolve()
    if _agent is None or _agent_skills_base != base:
        _agent = _build_agent(base, provider=provider, model_id=model_id, api_key=api_key)
        _agent_skills_base = base
    return _agent


def messages_from_chat(messages: List[dict]) -> List[BaseMessage]:
    """将前端格式 [{"role":"user"|"assistant","content":"..."}] 转为 LangChain Message 列表。"""
    out: List[BaseMessage] = []
    for m in messages:
        role = (m.get("role") or "user").lower()
        content = m.get("content") or ""
        if role == "user":
            out.append(HumanMessage(content=content))
        elif role == "assistant":
            out.append(AIMessage(content=content))
    return out


def stream_chat(
    user_message: str,
    history: Optional[List[dict]] = None,
    skills_base: Optional[Path] = None,
    provider: str = "openai",
    model_id: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Generator[str, None, None]:
    """
    流式对话：根据用户输入与可选历史，迭代产出 SSE 事件行（含 data: 前缀与双换行）。
    事件类型：delta（文本块）、tool_call（工具调用）、done、error。
    """
    history = history or []
    try:
        agent = get_agent(skills_base=skills_base, provider=provider, model_id=model_id, api_key=api_key)
        messages_lc = messages_from_chat(history)
        messages_lc.append(HumanMessage(content=user_message))
        state = {"messages": messages_lc}

        last_content = ""
        for chunk in agent.stream(state, stream_mode="values"):
            state = chunk
            latest = (chunk.get("messages") or [])[-1]
            if not isinstance(latest, AIMessage):
                continue
            new_content = latest.content or ""
            if new_content:
                # 计算增量内容（不 strip，保留原始格式）
                if new_content.startswith(last_content):
                    delta = new_content[len(last_content):]
                else:
                    delta = new_content
                last_content = new_content
                if delta:
                    payload = json.dumps({"type": "delta", "content": delta}, ensure_ascii=False)
                    yield f"data: {payload}\n\n"
            tool_calls = getattr(latest, "tool_calls", None) or []
            for tc in tool_calls:
                name = tc.get("name") or ""
                args = tc.get("args") or {}
                payload = json.dumps({"type": "tool_call", "name": name, "args": args}, ensure_ascii=False)
                yield f"data: {payload}\n\n"

        yield "data: {\"type\":\"done\"}\n\n"
    except Exception as e:
        logger.exception("stream_chat error")
        payload = json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False)
        yield f"data: {payload}\n\n"
