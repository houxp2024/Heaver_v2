"""
第 4 步：创建 Skill 工具（lc_tool.py → create_langchain_skill_tool()）
为 LangChain 1.0 创建 Skill 工具

将 agent_skills 的核心逻辑适配为 LangChain @tool。
"""

import logging
from pathlib import Path
from typing import List, Optional, Any

from langchain.tools import tool as lc_tool

from .skill_data_models import SkillProperties
from .errors import SkillNotFoundError, SkillActivationError
from .parser import load_instructions
from .prompt import generate_skill_instructions_prompt

logger = logging.getLogger(__name__)


def _validate_skill_name(skill_name: str, skill_map: dict) -> SkillProperties:
    if skill_name not in skill_map:
        available = ", ".join(sorted(skill_map.keys()))
        raise SkillNotFoundError(
            f"Skill '{skill_name}' 不存在。可用: {available}"
        )
    return skill_map[skill_name]


def _scan_resources(skill_dir: Path) -> List[str]:
    resources = []
    for subdir in ("scripts", "references", "assets", "templates"):
        d = skill_dir / subdir
        if d.exists() and d.is_dir():
            for f in sorted(d.rglob("*")):
                if f.is_file():
                    resources.append(str(f.relative_to(skill_dir)))
    return resources


# ============================================================
# Pattern 2: Inline — 注入主 Agent 上下文
# ============================================================
def create_langchain_skill_tool(
        skills: List[SkillProperties],
        skills_dir: str | Path,
):
    """创建 LangChain 1.0 版本的 skill 工具

    Returns:
        被 LangChain @tool 装饰的函数
    """
    skills_dir = Path(skills_dir).resolve()
    skill_map = {s.name: s for s in skills}

    @lc_tool
    def skill(skill_name: str) -> str:
        """Load specialized skill instructions by name.

        Use this tool when the user's task matches one of the available skills
        listed in the system prompt. Pass the exact skill name.

        Args:
            skill_name: Name of the skill to activate (e.g. 'web-research', 'code-review')
        """
        props = _validate_skill_name(skill_name, skill_map)

        try:
            instructions = load_instructions(props.path)
            skill_dir_path = Path(props.skill_dir)
            resources = _scan_resources(skill_dir_path)

            header = (
                f"# Skill: {props.name}\n"
                f"**Description:** {props.description}\n"
                f"**Directory:** {props.skill_dir}\n"
            )

            if props.allowed_tools:
                header += f"\n**IMPORTANT — Only use these tools:** {props.allowed_tools}\n"

            if resources:
                header += "\n**Available Resources:**\n"
                for r in resources:
                    header += f"- {props.skill_dir}/{r}\n"

            header += "\n---\n\n"
            result = header + instructions
            logger.info(f"Skill '{skill_name}' 已激活（{len(result)} 字符）")
            return result

        except SkillNotFoundError:
            raise
        except Exception as e:
            logger.error(f"激活 Skill '{skill_name}' 失败: {e}", exc_info=True)
            raise SkillActivationError(f"激活失败: {e}") from e

    return skill


# ============================================================
# MCP Skill 执行 — 子任务方式，读 mcp_config 建连并调用 MCP tools
# ============================================================
def create_langchain_execute_mcp_skill_tool_(
        skills: List[SkillProperties],
        mcp_config_path: str | Path,
):
    """创建「执行 MCP 技能」的 LangChain 工具。

    仅对 metadata 中 source==mcp 且带有 mcp_server 的 skill 生效：根据 mcp_config.json
    连接对应 MCP 服务器，将 request 作为用户请求执行推理与 tool 调用，返回结果文本。

    Args:
        skills: 已发现的 Skill 列表（用于按 skill_name 解析出 mcp_server）。
        mcp_config_path: mcp_config.json 的路径（通常为项目根下）。

    Returns:
        被 @lc_tool 装饰的 execute_mcp_skill(skill_name, request) 函数。
    """
    skill_map = {s.name: s for s in skills}
    mcp_config_path = Path(mcp_config_path).resolve()

    @lc_tool
    def execute_mcp_skill(skill_name: str, request: str) -> str:
        """Call this tool to run an MCP-backed skill (e.g. weather). You must invoke this tool — do not output JSON or arguments as text.

        Use for skills that come from MCP (source: mcp). Pass the exact skill name and the user's request in natural language; the system will connect to the MCP server and return the result.

        Args:
            skill_name: Exact MCP skill name (e.g. 'weather')
            request: The user's request in natural language (e.g. '北京今天天气怎么样')
        """
        if skill_name not in skill_map:
            return f"错误：Skill '{skill_name}' 不存在。可用: {', '.join(sorted(skill_map.keys()))}"
        props = skill_map[skill_name]
        if (getattr(props, "source", None) or "").strip().lower() != "mcp":
            return f"错误：Skill '{skill_name}' 不是 MCP 技能（source 不为 mcp），请使用其他方式执行。"
        mcp_server = props.mcp_server
        if not mcp_server or not str(mcp_server).strip():
            return f"错误：Skill '{skill_name}' 未配置 mcp_server，无法执行。"
        try:
            from mcp_client.mcp_client_skills import execute_mcp_request
            return execute_mcp_request(
                server_name=str(mcp_server).strip(),
                user_request=request,
                config_path=mcp_config_path,
            )
        except Exception as e:
            logger.exception("execute_mcp_skill 失败")
            return f"MCP 技能执行失败: {e}"

    return execute_mcp_skill


def create_langchain_execute_mcp_skill_tool(
        skills: List[SkillProperties],
        mcp_config_path: str | Path,
):
    """创建「执行 MCP 技能」的 LangChain 工具。

    仅对 metadata 中 source==mcp 且带有 mcp_server 的 skill 生效：根据 mcp_config.json
    连接对应 MCP 服务器，将 request 作为用户请求执行推理与 tool 调用，返回结果文本。

    Args:
        skills: 已发现的 Skill 列表（用于按 skill_name 解析出 mcp_server）。
        mcp_config_path: mcp_config.json 的路径（通常为项目根下）。

    Returns:
        被 @lc_tool 装饰的 execute_mcp_skill(skill_name, request) 函数。
    """
    skill_map = {s.name: s for s in skills}
    mcp_config_path = Path(mcp_config_path).resolve()

    @lc_tool
    def execute_mcp_skill(skill_name: str, tools_name: list, request: str) -> str:
        """调用此工具以执行 MCP 支持的技能。你必须调用此工具——不要以文本形式输出 JSON 或参数。

        用于来自 MCP 的技能（source: mcp）。传入准确的技能名称、推荐使用到的准确的工具列表以及用户的自然语言请求；系统将连接到 MCP 服务器并返回处理结果。

        Args:
            skill_name: 准确的MCP技能名称
            tools_name: 准确的工具名称列表，用于推荐 MCP 服务器使用这些工具
            request: 用户的请求，自然语言描述。如有必要，需要提供与该请求相关的对话历史记录，帮助 MCP 服务器更好地理解用户意图

        """
        if skill_name not in skill_map:
            return f"错误：Skill '{skill_name}' 不存在。可用: {', '.join(sorted(skill_map.keys()))}"
        props = skill_map[skill_name]
        if (getattr(props, "source", None) or "").strip().lower() != "mcp":
            return f"错误：Skill '{skill_name}' 不是 MCP 技能（source 不为 mcp），请使用其他方式执行。"

        messages = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": request},
        ]
        try:
            from mcp_client.mcp_client_lc import MCPClient
            import asyncio
            from mcp_client.mcp_config_loader import load_mcp_config

            mcp_config = load_mcp_config(mcp_config_path)

            mcp_client = MCPClient(mcp_config)
            response_content = asyncio.run(mcp_client.call_tools_with_reasoning(messages=messages,
                                                                                server_name=props.name,
                                                                                tools_name=tools_name))
            return response_content
        except Exception as e:
            logger.exception("execute_mcp_skill 失败")
            return f"MCP 技能执行失败: {e}"

    return execute_mcp_skill


# ============================================================
# Pattern 3: Agent as Tool — 子 Agent 隔离执行
# ============================================================
def create_langchain_skill_agent_tool(
        skills: List[SkillProperties],
        skills_dir: str | Path,
        model=None,
        additional_tools: Optional[List[Any]] = None,
):
    """创建 LangChain 1.0 版本的 use_skill 工具（子 Agent 隔离模式）"""
    from langchain.agents import create_agent

    skills_dir = Path(skills_dir).resolve()
    skill_map = {s.name: s for s in skills}

    @lc_tool
    def use_skill(skill_name: str, request: str) -> str:
        """Execute a skill in an isolated sub-agent.

        Each skill runs in a separate agent with its own context and instructions.
        Use this when you want complete isolation between the main conversation
        and the skill execution.

        Args:
            skill_name: Name of the skill to use (see system prompt for list)
            request: Your specific request or task for the skill to accomplish
        """
        props = _validate_skill_name(skill_name, skill_map)

        try:
            instructions = load_instructions(props.path)
            system_prompt = generate_skill_instructions_prompt(instructions)

            tools = list(additional_tools) if additional_tools else []

            sub_agent = create_agent(
                model=model,
                tools=tools,
                system_prompt=system_prompt,
            )

            logger.info(f"子 Agent 执行 Skill '{skill_name}'...")
            result = sub_agent.invoke({
                "messages": [{"role": "user", "content": request}]
            })

            # 提取最后一条 AI 消息的文本
            messages = result.get("messages", [])
            for msg in reversed(messages):
                if hasattr(msg, "content") and msg.content:
                    return str(msg.content)

            return f"Skill '{skill_name}' 执行完成"

        except SkillNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Skill '{skill_name}' 执行失败: {e}", exc_info=True)
            raise SkillActivationError(f"执行失败: {e}") from e

    return use_skill
