"""
Skill 扫描目录配置 —— 统一入口，便于后续增删扫描目录。

修改 DEFAULT_SKILL_DIRS 即可增加或减少要扫描的目录名（相对于 base_path）。
"""

from pathlib import Path
from typing import List

# 默认扫描的子目录名（相对于传入的 base_path，如项目根）
# 后续新增目录只需在此列表中追加即可
# - skills: 手写 / 项目内 Skill
# - mcp_skills: 通常由 MCP 概括脚本（如 summarize_all_mcp_servers）写入的 Skill
DEFAULT_SKILL_DIRS: List[str] = [
    "skills",
    "mcp_skills",
]


def get_default_skill_dirs() -> List[str]:
    """返回默认的 Skill 扫描目录名列表，调用方可在其基础上修改或直接使用。"""
    return DEFAULT_SKILL_DIRS


def get_skills_base_path() -> Path:
    """返回默认的 Skill 根路径（即这些子目录的父目录）。默认为当前工作目录，调用方也可自行指定。"""
    return Path.cwd()
