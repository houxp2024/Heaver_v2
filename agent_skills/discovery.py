"""
第 1 步：目录扫描（discovery.py）
Skill 发现模块 —— 单目录扫描 discover_skills()，多目录统一入口 discover_skills_from_dirs()
"""

import logging
from pathlib import Path
from typing import List, Optional

from .parser import find_skill_md, load_metadata
from .validator import validate
from .skill_data_models import SkillProperties
from .config import get_default_skill_dirs

logger = logging.getLogger(__name__)


def _is_safe_path(path: Path) -> bool:
    """检查路径是否安全（无符号链接逃逸等）"""
    try:
        resolved = path.resolve()
        return resolved.exists() and not str(resolved).startswith("/proc")
    except (OSError, ValueError):
        return False


def discover_skills(skills_dir: str | Path) -> List[SkillProperties]:
    """扫描指定目录，发现并返回所有合法 Skill 的元数据

    Args:
        skills_dir: 包含 skill 子目录的根目录

    Returns:
        按名称排序的 SkillProperties 列表
    """
    skills_dir = Path(skills_dir).resolve()

    if not skills_dir.exists() or not skills_dir.is_dir():
        logger.warning(f"Skills 目录不存在: {skills_dir}")
        return []

    skills: List[SkillProperties] = []

    for entry in sorted(skills_dir.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name.startswith(".") or entry.name.startswith("_"):
            continue
        if not _is_safe_path(entry):
            logger.warning(f"跳过不安全路径: {entry}")
            continue

        # 校验
        errors = validate(entry)
        if errors:
            logger.warning(f"跳过无效 Skill '{entry.name}': {errors}")
            continue

        # 加载元数据
        skill_md = find_skill_md(entry)
        if skill_md is None:
            continue

        try:
            props = load_metadata(skill_md)
            skills.append(props)
            logger.info(f"发现 Skill: {props.name}")
        except Exception as e:
            logger.warning(f"加载 Skill '{entry.name}' 失败: {e}")

    logger.info(f"共发现 {len(skills)} 个 Skill")
    return sorted(skills, key=lambda s: s.name)


def discover_skills_from_dirs(
    base_path: str | Path,
    dirs: Optional[List[str]] = None,
) -> List[SkillProperties]:
    """从多个子目录一起扫描 Skill，合并去重后返回（同名保留先扫描到的）。

    Args:
        base_path: 根路径，与 dirs 中的子目录名拼接得到完整扫描路径。
        dirs: 要扫描的子目录名列表，如 ["skills", "mcp_skills"]。
              为 None 时使用 config.get_default_skill_dirs()。

    Returns:
        按 name 排序的 SkillProperties 列表（含多目录合并结果）。
    """
    base_path = Path(base_path).resolve()
    dirs = dirs if dirs is not None else get_default_skill_dirs()

    all_skills: List[SkillProperties] = []
    seen_names: set[str] = set()

    for subdir in dirs:
        skills_dir = base_path / subdir
        skills = discover_skills(skills_dir)
        for s in skills:
            if s.name in seen_names:
                logger.warning("Skill 名称重复 '%s'，已存在，跳过来自 %s 的重复项", s.name, skills_dir)
                continue
            seen_names.add(s.name)
            all_skills.append(s)

    result = sorted(all_skills, key=lambda s: s.name)
    logger.info("多目录扫描完成，共 %s 个 Skill（目录: %s）", len(result), dirs)
    return result
