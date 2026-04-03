"""
对 mcp_config.json 中尚未填写 skill_md_path 的 MCP 服务进行功能概括，
并将结果写入 mcp_server_skill/<server_name>/SKILL.md，最后回写 skill_md_path。

- 概括逻辑使用 mcp_client_skills.MCPClient.summarize_mcp_server（不修改 mcp_client_skills.py）。
- 连接失败：按 server 独立连接，单个失败仅跳过并记录日志，不写入 SKILL.md，不更新 skill_md_path。
- 当前为顺序处理，不做并发。
"""

import asyncio
import logging
import sys
from pathlib import Path
from typing import Any

# 项目根
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 将项目根加入 path 以便可单独运行
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp_client.mcp_config_loader import (
    load_mcp_config,
    get_pending_server_names,
    mcp_config_to_client_list,
    skill_md_path_for_server,
    update_config_skill_md_path,
    get_normalized_server_name,
    DEFAULT_SKILL_DIR,
    PROJECT_ROOT,
)
from mcp_client.mcp_client_lc import MCPClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

MAX_DESCRIPTION_LENGTH = 1024  # 与 agent_skills validator 一致


def build_skill_md_content(
    summary: dict[str, Any], normalized_name: str, mcp_server_name: str
) -> str:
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


async def run(
    config_path: Path | None = None,
    force: bool = False,
    server_filter: list[str] | None = None,
) -> None:
    """
    - config_path: mcp_config.json 路径，默认项目根下。
    - force: 若为 True，忽略 skill_md_path，对所有在 server_filter 中的 server 重新概括。
    - server_filter: 若指定，只处理这些 server；否则处理「待处理」或（force 时）全部。
    """
    config_path = config_path or (PROJECT_ROOT / "mcp_config.json")
    mcp_config = load_mcp_config(config_path)

    if force and server_filter:
        pending = server_filter
    elif force:
        pending = [item["server_name"] for item in mcp_config if isinstance(item, dict) and item.get("server_name")]
    else:
        pending = get_pending_server_names(mcp_config)
        if server_filter:
            pending = [s for s in pending if s in server_filter]

    if not pending:
        logger.info("没有需要处理的 MCP 服务（pending 为空）。")
        return

    client_list = mcp_config_to_client_list(mcp_config, server_names=pending)
    if not client_list:
        logger.warning("转换后无有效 server 配置，退出。")
        return

    # 使用 mcp_client_skills.MCPClient.summarize_mcp_server；按 server 独立连接以实现单点失败不影响其他
    for server_name in pending:
        one_config = [c for c in client_list if c["server_name"] == server_name]
        if not one_config:
            continue

        try:
            client = MCPClient(one_config)

            logger.info("正在概括: %s", server_name)
            summary = await client.summarize_mcp_server_structured(server_name)
        except Exception as e:
            logger.exception("处理 %s 时发生异常: %s", server_name, e)
            continue

        if not isinstance(summary, dict):
            logger.warning("跳过 %s：概括返回非 dict（可能 JSON 解析失败）。", server_name)
            continue
        if not summary.get("mcp_server_name") and not summary.get("server_description"):
            logger.warning("跳过 %s：概括结果缺少必要字段。", server_name)
            continue

        normalized_name = get_normalized_server_name(server_name)
        skill_dir = PROJECT_ROOT / DEFAULT_SKILL_DIR / normalized_name
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_md_file = skill_dir / "SKILL.md"

        content = build_skill_md_content(summary, normalized_name, server_name)
        skill_md_file.write_text(content, encoding="utf-8")
        logger.info("已写入: %s", skill_md_file)

        relative_path = skill_md_path_for_server(server_name)
        update_config_skill_md_path(mcp_config, server_name, relative_path, config_path)
        logger.info("已更新配置 skill_md_path: %s -> %s", server_name, relative_path)

    logger.info("全部完成。")


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="对 mcp_config 中未处理的 MCP 服务做功能概括并写入 SKILL.md")
    parser.add_argument("--config", type=Path, default=None, help="mcp_config.json 路径")
    parser.add_argument("--force", action="store_true", help="忽略 skill_md_path，对指定或全部 server 重新概括")
    parser.add_argument("--server", action="append", dest="mcp_servers", metavar="NAME", help="只处理指定 server，可多次指定")
    args = parser.parse_args()
    asyncio.run(run(config_path=args.config, force=args.force, server_filter=args.mcp_servers))


if __name__ == "__main__":
    main()
