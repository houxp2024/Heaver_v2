"""Skill 校验器 —— 遵循 AgentSkills.io 规范"""

import unicodedata
from pathlib import Path
from typing import Optional

from .errors import ParseError
from .parser import find_skill_md, _parse_skill_md

MAX_SKILL_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024

ALLOWED_FIELDS = {
    "name", "description", "license",
    "allowed-tools", "metadata", "compatibility",
    "source", "mcp_server",
}


def validate_metadata(metadata: dict, skill_dir: Optional[Path] = None) -> list[str]:
    """校验已解析的 Skill 元数据"""
    errors = []

    # 字段白名单
    extra = set(metadata.keys()) - ALLOWED_FIELDS
    if extra:
        errors.append(f"未知字段: {', '.join(sorted(extra))}")

    # name 校验
    name = metadata.get("name")
    if not name or not isinstance(name, str) or not name.strip():
        errors.append("缺少必需字段 'name'")
    else:
        name = unicodedata.normalize("NFKC", name.strip())
        if len(name) > MAX_SKILL_NAME_LENGTH:
            errors.append(f"名称超过 {MAX_SKILL_NAME_LENGTH} 字符限制")
        if name != name.lower():
            errors.append(f"名称 '{name}' 必须为小写")
        if name.startswith("-") or name.endswith("-"):
            errors.append("名称不能以连字符开头或结尾")
        if "--" in name:
            errors.append("名称不能包含连续连字符")
        if not all(c.isalnum() or c == "-" for c in name):
            errors.append(f"名称 '{name}' 包含无效字符，只允许字母、数字和连字符")
        if skill_dir:
            dir_name = unicodedata.normalize("NFKC", skill_dir.name)
            if dir_name != name:
                errors.append(f"目录名 '{skill_dir.name}' 必须与 skill 名称 '{name}' 匹配")

    # description 校验
    desc = metadata.get("description")
    if not desc or not isinstance(desc, str) or not desc.strip():
        errors.append("缺少必需字段 'description'")
    elif len(desc) > MAX_DESCRIPTION_LENGTH:
        errors.append(f"描述超过 {MAX_DESCRIPTION_LENGTH} 字符限制")

    return errors


def validate(skill_dir: Path) -> list[str]:
    """校验完整的 Skill 目录"""
    skill_dir = Path(skill_dir)

    if not skill_dir.exists():
        return [f"路径不存在: {skill_dir}"]
    if not skill_dir.is_dir():
        return [f"不是目录: {skill_dir}"]

    skill_md = find_skill_md(skill_dir)
    if skill_md is None:
        return ["缺少必需文件: SKILL.md"]

    try:
        content = skill_md.read_text(encoding="utf-8")
        metadata, _ = _parse_skill_md(content)
    except ParseError as e:
        return [str(e)]

    return validate_metadata(metadata, skill_dir)
