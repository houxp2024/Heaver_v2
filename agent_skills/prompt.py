"""
第 3 步：生成系统提示词（prompt.py → generate_skills_prompt()）
系统提示词生成模块 —— 将 Skill 元数据注入 system prompt

"""

from typing import List
from .skill_data_models import SkillProperties


SKILLS_SYSTEM_PROMPT = """# Agent Skills

You have access to specialized skills that extend your capabilities.
Skills are modular packages containing instructions, resources, and scripts.

## Available Skills

The following skills are available. Use them when relevant to the task:

{skills_list}

## How to Use Skills

**Progressive Disclosure** — load skill information only when needed:

1. When a skill is relevant to the current task, use the `skill` tool:
   `skill(skill_name="<name>")` to read the full instructions.
2. After reading instructions, use `file_read` to access resource files
   (scripts/, references/, assets/) as mentioned in the instructions.
3. Use `shell` to execute scripts if needed.

**Best practices:**
- Select skills based on task relevance and descriptions listed above
- Load only what you need, when you need it (progressive disclosure)
- Follow the skill's documented usage patterns and examples
{mcp_skills_hint}
"""

MCP_SKILLS_HINT = """
## MCP-backed Skills (important)

The following skills are backed by MCP servers: **{mcp_skill_names}**.

To perform the actual operation you **MUST call the tool** `execute_mcp_skill` with arguments (skill_name and request). Do NOT output JSON or tool arguments as plain text in your message — the tool must be invoked so the system can connect to the MCP server.

- Step 1 (required): use `skill(skill_name="<name>")` to load the skill instructions.
- Step 2 (required): call the tool `execute_mcp_skill()` to execute the operation.
"""


def generate_skills_prompt(skills: List[SkillProperties]) -> str:
    """生成包含所有 Skill 元数据的系统提示词

    Args:
        skills: SkillProperties 列表

    Returns:
        格式化的系统提示词字符串
    """
    if not skills:
        return ""

    lines = []
    for s in sorted(skills, key=lambda x: x.name):
        lines.append(f"- **{s.name}**: {s.description}")
        if s.allowed_tools:
            lines.append(f"  (Allowed tools: {s.allowed_tools})")

    skills_list = "\n".join(lines)

    mcp_skills = [s for s in skills if (getattr(s, "source", None) or "").strip().lower() == "mcp"]
    if mcp_skills:
        mcp_skill_names = ", ".join(sorted(s.name for s in mcp_skills))
        mcp_skills_hint = MCP_SKILLS_HINT.format(mcp_skill_names=mcp_skill_names)
    else:
        mcp_skills_hint = ""

    return SKILLS_SYSTEM_PROMPT.format(skills_list=skills_list, mcp_skills_hint=mcp_skills_hint)


def generate_skill_instructions_prompt(instructions: str) -> str:
    """为子 Agent 生成系统提示词（包含 Skill 完整指令）"""
    return (
        "You are a specialized AI assistant. "
        "Follow the instructions below precisely.\n\n"
        f"{instructions}"
    )
