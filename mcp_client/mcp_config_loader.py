"""
从 mcp_config.json 加载配置（列表格式），并转换为 MCPClient 所需的列表格式。
支持 skill_md_path：缺失或为空表示该 server 尚未做功能概括，需要处理。

配置格式示例：
[
  {
    "server_name": "weather",
    "transport_type": "streamable-http",
    "url": "http://localhost:8001/mcp",
    "skill_md_path": ""
  }
]
"""

import json
import logging
import unicodedata
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# 项目根目录（mcp_config.json 所在目录）
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_SKILL_DIR = "mcp_skills"


def _normalize_server_name(name: str) -> str:
    """将 server 名规范化为 skill 目录名 / frontmatter name，与 agent_skills validator 一致：NFKC、小写、仅字母数字和连字符。"""
    s = unicodedata.normalize("NFKC", name.strip()).lower()
    s = "".join(c if c.isalnum() or c == "-" else "-" for c in s)
    s = "-".join(filter(None, s.split("-")))  # 合并连续连字符
    if s.startswith("-"):
        s = s[1:]
    if s.endswith("-"):
        s = s[:-1]
    s = (s or name.lower().replace(" ", "-"))[:64]  # 长度上限 64
    return s


def load_mcp_config(config_path: Path | None = None) -> list[dict[str, Any]]:
    """
    加载 mcp_config.json，返回 server 配置列表。
    每项为 dict，包含 server_name、transport_type、url、skill_md_path 等。
    """
    path = config_path or (PROJECT_ROOT / "mcp_config.json")
    if not path.exists():
        raise FileNotFoundError(f"未找到配置文件: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("mcp_config.json 应为 server 配置列表（array）")
    return data


def server_needs_summary(server_config: dict[str, Any]) -> bool:
    """skill_md_path 缺失或为空则视为需要处理。"""
    path = server_config.get("skill_md_path")
    return not path or not str(path).strip()


def get_pending_server_names(mcp_config: list[dict[str, Any]]) -> list[str]:
    """返回尚未写入 SKILL.md 的 server 名称列表。"""
    return [
        item["server_name"] for item in mcp_config
        if isinstance(item, dict) and "server_name" in item and server_needs_summary(item)
    ]


def mcp_config_to_client_list(
        mcp_config: list[dict[str, Any]],
        server_names: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    将 mcp_config 转为 MCPClient 使用的 server_config 列表。
    配置项已包含 server_name、transport_type、url，直接筛选并提取所需字段。
    server_names: 若指定，只转换这些 server；否则转换全部。
    """
    result = []
    for item in mcp_config:
        if not isinstance(item, dict):
            continue
        name = item.get("server_name")
        if not name:
            logger.warning("配置项缺少 server_name，已跳过: %s", item)
            continue
        if server_names is not None and name not in server_names:
            continue
        transport_type = item.get("transport_type") or ""
        url = item.get("url") or ""
        if not url:
            logger.warning("server %s 缺少 url，已跳过", name)
            continue
        if transport_type not in ("stdio", "sse", "streamable-http"):
            logger.warning("server %s 的 transport_type 无效: %s，已跳过", name, transport_type)
            continue
        result.append({
            "server_name": name,
            "url": url,
            "transport_type": transport_type,
        })
    return result


def skill_md_path_for_server(server_name: str, skill_dir: str = DEFAULT_SKILL_DIR) -> str:
    """返回该 server 对应的 SKILL.md 相对路径（相对项目根）。"""
    normalized = _normalize_server_name(server_name)
    return f"{skill_dir}/{normalized}/SKILL.md"


def update_config_skill_md_path(
        mcp_config: list[dict[str, Any]],
        server_name: str,
        relative_path: str,
        config_path: Path | None = None,
) -> None:
    """将某 server 的 skill_md_path 更新并写回 mcp_config.json。"""
    for item in mcp_config:
        if isinstance(item, dict) and item.get("server_name") == server_name:
            item["skill_md_path"] = relative_path
            break
    path = config_path or (PROJECT_ROOT / "mcp_config.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(mcp_config, f, ensure_ascii=False, indent=2)


def get_normalized_server_name(server_name: str) -> str:
    """供外部使用：得到与 skill 目录名一致的名称。"""
    return _normalize_server_name(server_name)
