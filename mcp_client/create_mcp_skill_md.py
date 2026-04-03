import logging
from typing import Any

logger = logging.getLogger(__name__)

MAX_DESCRIPTION_LENGTH = 1024  # 与 agent_skills validator 一致


def build_skill_md_content(summary: dict[str, Any], normalized_name: str) -> str:
    """
    根据 mcp_client_skills.summarize_mcp_server 返回的 dict 生成符合 agent_skills 规范的 SKILL.md。
    summary 格式: {"mcp_server_name": "...", "server_description": "...", "tools": [{"tool_name": "...", "tool_description": "..."}, ...]}
    会写入 source: mcp 与 mcp_server，以便 agent 识别为 MCP 技能并走 execute_mcp_skill。
    """
    server_desc = (summary.get("server_description") or "").strip()
    desc = server_desc
    if len(desc) > MAX_DESCRIPTION_LENGTH:
        desc = desc[: MAX_DESCRIPTION_LENGTH - 3] + "..."

    lines = [
        "---",
        f"name: {normalized_name}",
        f"description: {desc}",
        "source: mcp",
        # f"mcp_server: {mcp_server_name}",
        "---",
        "",
        f"# {summary.get('mcp_server_name', '')}",
        "",
        "## 服务概述",
        "",
        server_desc or "(无描述)",
        "",
    ]

    tools = summary.get("tools") or []
    if tools:
        lines.append("## 可用的工具列表")
        lines.append("")
        for t in tools:
            name = t.get("tool_name", "") if isinstance(t, dict) else getattr(t, "tool_name", "")
            td = t.get("tool_description", "") if isinstance(t, dict) else getattr(t, "tool_description", "")
            lines.append(f"- **{name}**：{td}")
        lines.append("")

    return "\n".join(lines)
