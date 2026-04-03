"""
第 2 步：解析元数据（parser.py → load_metadata()）
SKILL.md 解析器 —— 三阶段渐进式加载

Phase 1: load_metadata()    — 仅加载 frontmatter（~100 tokens/skill）
Phase 2: load_instructions() — 加载 markdown body（<5000 tokens）
Phase 3: load_resource()     — 按需加载资源文件
"""

import logging
from pathlib import Path
from typing import Optional, Tuple

import frontmatter

from .errors import ParseError
from .skill_data_models import SkillProperties

logger = logging.getLogger(__name__)

MAX_RESOURCE_SIZE = 10 * 1024 * 1024  # 10 MB


def find_skill_md(skill_dir: Path) -> Optional[Path]:
    """在目录中查找 SKILL.md（大小写不敏感）"""
    for name in ("SKILL.md", "skill.md"):
        path = skill_dir / name
        if path.exists() and path.is_file():
            return path
    return None


def _parse_skill_md(content: str) -> Tuple[dict, str]:
    """解析 SKILL.md 内容，使用 python-frontmatter 分离 YAML frontmatter 和 markdown body"""
    try:
        post = frontmatter.loads(content)
    except Exception as e:
        raise ParseError(f"SKILL.md frontmatter 解析失败: {e}")

    metadata = post.metadata
    if not isinstance(metadata, dict):
        raise ParseError("YAML frontmatter 必须是键值对字典")

    body = (post.content or "").strip()
    return metadata, body


def load_metadata(skill_md_path: Path) -> SkillProperties:
    """Phase 1: 仅加载元数据（~100 tokens）

    Args:
        skill_md_path: SKILL.md 的路径

    Returns:
        SkillProperties 对象（不含 instructions body）
    """
    content = skill_md_path.read_text(encoding="utf-8")
    metadata, _ = _parse_skill_md(content)

    if "name" not in metadata:
        raise ParseError(f"缺少必需字段 'name': {skill_md_path}")
    if "description" not in metadata:
        raise ParseError(f"缺少必需字段 'description': {skill_md_path}")

    skill_dir = skill_md_path.parent

    return SkillProperties(
        name=metadata["name"],
        description=metadata["description"],
        path=str(skill_md_path.resolve()),
        skill_dir=str(skill_dir.resolve()),
        license=metadata.get("license"),
        compatibility=metadata.get("compatibility"),
        allowed_tools=metadata.get("allowed-tools"),
        source=metadata.get("source"),
        mcp_server=metadata.get("mcp_server"),
        metadata={
            k: v for k, v in metadata.items()
            if k not in (
                "name", "description", "license", "compatibility", "allowed-tools",
                "source", "mcp_server",
            )
        } or None,
    )


def load_instructions(skill_md_path: str | Path) -> str:
    """Phase 2: 加载完整指令内容（markdown body）

    Args:
        skill_md_path: SKILL.md 的路径

    Returns:
        Markdown body 字符串
    """
    path = Path(skill_md_path)
    content = path.read_text(encoding="utf-8")
    _, body = _parse_skill_md(content)
    return body


def load_resource(skill_dir: str | Path, resource_path: str) -> str:
    """Phase 3: 安全加载资源文件

    Args:
        skill_dir: Skill 目录路径
        resource_path: 相对于 skill_dir 的资源文件路径

    Returns:
        资源文件内容

    Raises:
        ParseError: 路径不安全或文件过大
    """
    base = Path(skill_dir).resolve()
    target = (base / resource_path).resolve()

    # 路径遍历防护
    if not str(target).startswith(str(base)):
        raise ParseError(f"路径遍历攻击检测: {resource_path}")

    if not target.exists():
        raise ParseError(f"资源文件不存在: {target}")

    if target.stat().st_size > MAX_RESOURCE_SIZE:
        raise ParseError(f"资源文件超过 10MB 限制: {target}")

    return target.read_text(encoding="utf-8")
