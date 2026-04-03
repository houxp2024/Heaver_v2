"""Agent Skills for Strands Agents SDK

遵循 AgentSkills.io 规范的模块化 Skill 系统。
支持渐进式披露（Progressive Disclosure）。
"""

from .skill_data_models import SkillProperties
from .parser import find_skill_md, load_metadata, load_instructions, load_resource
from .validator import validate, validate_metadata
from .discovery import discover_skills, discover_skills_from_dirs
from .config import DEFAULT_SKILL_DIRS, get_default_skill_dirs, get_skills_base_path
from .prompt import generate_skills_prompt, generate_skill_instructions_prompt
# from .tool import create_skill_tool, create_skill_agent_tool
from .errors import (
    SkillError, ParseError, ValidationError,
    SkillNotFoundError, SkillActivationError,
)

__version__ = "1.0.0"

__all__ = [
    "SkillProperties",
    "find_skill_md", "load_metadata", "load_instructions", "load_resource",
    "validate", "validate_metadata",
    "discover_skills", "discover_skills_from_dirs",
    "DEFAULT_SKILL_DIRS", "get_default_skill_dirs", "get_skills_base_path",
    "generate_skills_prompt", "generate_skill_instructions_prompt",
    # "create_skill_tool", "create_skill_agent_tool",
    "SkillError", "ParseError", "ValidationError",
    "SkillNotFoundError", "SkillActivationError",
]

# 在 __init__.py 末尾追加
from .lc_tool import (
    create_langchain_skill_tool,
    create_langchain_skill_agent_tool,
    create_langchain_execute_mcp_skill_tool,
)

__all__ += [
    "create_langchain_skill_tool",
    "create_langchain_skill_agent_tool",
    "create_langchain_execute_mcp_skill_tool",
]
