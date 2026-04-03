"""Skill 数据模型"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SkillProperties:
    """Skill 元数据，对应 SKILL.md 中 YAML frontmatter 解析结果"""

    name: str
    description: str
    path: str           # SKILL.md 文件的绝对路径
    skill_dir: str      # Skill 目录的绝对路径

    license: Optional[str] = None
    compatibility: Optional[str] = None
    allowed_tools: Optional[str] = None
    source: Optional[str] = None       # 如 "mcp" 表示来源于 MCP 服务器
    mcp_server: Optional[str] = None   # 当 source=="mcp" 时，对应 mcp_config.json 中的 server_name
    metadata: Optional[dict] = field(default_factory=dict)

    def to_dict(self) -> dict:
        result = {
            "name": self.name,
            "description": self.description,
            "path": self.path,
            "skill_dir": self.skill_dir,
        }
        if self.license:
            result["license"] = self.license
        if self.compatibility:
            result["compatibility"] = self.compatibility
        if self.allowed_tools:
            result["allowed_tools"] = self.allowed_tools
        if self.source:
            result["source"] = self.source
        if self.mcp_server:
            result["mcp_server"] = self.mcp_server
        if self.metadata:
            result["metadata"] = self.metadata
        return result
