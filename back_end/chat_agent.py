"""
聊天 Agent 封装：复用 langchain_main 的 Agent 构建逻辑，提供流式输出生成器。
供 back_end.app 的流式接口使用。
"""

import json
import logging
import os
import sys
from pathlib import Path

from langchain.agents.middleware import SummarizationMiddleware
from langgraph.checkpoint.postgres import PostgresSaver

# 保证从项目根可导入 langchain_main（无论当前工作目录）
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from typing import Any, Generator, List, Optional

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from agent_skills import discover_skills_from_dirs, generate_skills_prompt
from agent_skills.lc_tool import create_langchain_skill_tool, create_langchain_execute_mcp_skill_tool

# 从项目根 langchain_main 复用，同时获取 workspace 路径
from langchain_main import get_model, read_file, run_command, _WORKSPACE_PATH

logger = logging.getLogger(__name__)

# 全局 Agent 实例与 checkpointer（懒加载）
_agent = None
_agent_skills_base: Optional[Path] = None
_checkpointer: Optional[PostgresSaver] = None
_checkpointer_ctx = None  # 保持上下文管理器引用，防止连接池被 GC 回收


def _get_db_url() -> str:
    """构建 PostgreSQL 连接 URL。"""
    POSTGRES_CONFIG = {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", 5432)),
        "user": os.getenv("POSTGRES_USER", "postgres"),
        "password": os.getenv("POSTGRES_PASSWORD", ""),
        "database": os.getenv("POSTGRES_DB", "code-os"),
    }
    return "postgresql://{}:{}@{}:{}/{}".format(
        POSTGRES_CONFIG["user"],
        POSTGRES_CONFIG["password"],
        POSTGRES_CONFIG["host"],
        POSTGRES_CONFIG["port"],
        POSTGRES_CONFIG["database"],
    )


def _get_checkpointer() -> PostgresSaver:
    """获取（或创建并缓存）全局 PostgresSaver checkpointer，保持连接存活。"""
    global _checkpointer, _checkpointer_ctx
    if _checkpointer is None:
        db_url = _get_db_url()
        logging.info(f"DB_URL: {db_url}")
        _checkpointer_ctx = PostgresSaver.from_conn_string(db_url)
        _checkpointer = _checkpointer_ctx.__enter__()
        _checkpointer.setup()
    return _checkpointer


def _build_agent(skills_base: Path, provider: str = "openai", model_id: Optional[str] = None,
                 api_key: Optional[str] = None):
    """构建 LangChain Agent，与 langchain_main.main() 逻辑一致。"""
    skills = discover_skills_from_dirs(skills_base)
    if not skills:
        raise ValueError("未发现任何 Skill，请检查 skills/ 与 mcp_skills/ 目录")

    base_prompt = (
        "You are a helpful AI assistant with specialized skills.\n"
        "Use the `skill` tool to load skill instructions when relevant.\n"
        "Use `read_file` to read files and `run_command` to execute shell commands.\n"
        "When you need to use a tool, you must actually invoke it (call the tool); do not output tool names or JSON arguments as plain text in your response.\n"
        "\n"
        f"IMPORTANT: All file operations are performed in the workspace directory: {_WORKSPACE_PATH}\n"
        "When creating files, use relative paths like 'output.xlsx' or 'reports/data.pdf'.\n"
        "When reading files, assume they are in the workspace unless you specify an absolute path.\n"
        "The workspace is the default location for all file operations."
    )
    skills_prompt = generate_skills_prompt(skills)
    system_prompt = f"{base_prompt}\n\n{skills_prompt}"

    skill_tool = create_langchain_skill_tool(skills, skills_base)
    tools: List[Any] = [skill_tool, read_file, run_command]

    mcp_config_path = skills_base / "mcp_config.json"
    if any((getattr(s, "source", None) or "").strip().lower() == "mcp" for s in skills):
        execute_mcp_skill_tool = create_langchain_execute_mcp_skill_tool(skills, mcp_config_path)
        tools.append(execute_mcp_skill_tool)
        logger.info("已注册 execute_mcp_skill 工具（MCP 技能可用）")

    model = get_model(provider, model_id, api_key)

    summarizer = SummarizationMiddleware(
        model=model,
        trigger=("tokens", 4000),
        keep=("messages", 20),
    )

    middleware = [summarizer]
    checkpointer = _get_checkpointer()

    logging.basicConfig(level=logging.INFO)

    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        middleware=middleware,
        checkpointer=checkpointer
    )
    return agent


def get_agent(skills_base: Optional[Path] = None, provider: str = "openai", model_id: Optional[str] = None,
              api_key: Optional[str] = None):
    """获取（或创建并缓存）Agent。skills_base 默认为当前工作目录。"""
    global _agent, _agent_skills_base
    base = Path(skills_base or ".").resolve()
    if _agent is None or _agent_skills_base != base:
        _agent = _build_agent(base, provider=provider, model_id=model_id, api_key=api_key)
        _agent_skills_base = base
    return _agent


def reload_skills(skills_base: Optional[Path] = None, provider: str = "openai",
                  model_id: Optional[str] = None, api_key: Optional[str] = None) -> int:
    """热重载 Skills：重新扫描目录、重建 Agent 实例，返回新发现的 Skill 数量。

    不会重启服务器进程，已有 HTTP 连接和正在进行的对话不会中断。
    后续新对话将使用新的 Agent（含更新后的 skills）。
    """
    global _agent, _agent_skills_base
    base = Path(skills_base or _agent_skills_base or ".").resolve()
    logger.info("开始热重载 Skills，扫描路径: %s", base)

    _agent = _build_agent(base, provider=provider, model_id=model_id, api_key=api_key)
    _agent_skills_base = base

    # 返回当前 skill 数量（从 discover 获取）
    skill_count = len(discover_skills_from_dirs(base))
    logger.info("Skills 热重载完成，共 %d 个 Skill", skill_count)
    return skill_count


def get_thread_messages(thread_id: str) -> List[dict]:
    """从 checkpointer 中获取指定 thread 的消息历史，返回前端格式。"""
    checkpointer = _get_checkpointer()
    config = {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}
    checkpoint_tuple = checkpointer.get_tuple(config)
    if not checkpoint_tuple or not checkpoint_tuple.checkpoint:
        return []

    # checkpoint 中的 channel_values 包含 messages
    channel_values = checkpoint_tuple.checkpoint.get("channel_values", {})
    messages_raw = channel_values.get("messages", [])

    result = []
    for msg in messages_raw:
        if isinstance(msg, HumanMessage):
            result.append({"role": "user", "content": msg.content or ""})
        elif isinstance(msg, AIMessage):
            content = msg.content or ""
            if content:  # 跳过空的 AI 消息（如纯工具调用）
                result.append({"role": "assistant", "content": content})
    return result


def list_threads() -> List[dict]:
    """列出所有对话 thread，返回 [{thread_id, title, updated_at}]。"""
    checkpointer = _get_checkpointer()
    # 直接查询数据库获取所有 thread_id
    try:
        with checkpointer._cursor() as cur:
            cur.execute(
                "SELECT DISTINCT thread_id FROM checkpoints "
                "WHERE checkpoint_ns = '' "
                "ORDER BY thread_id"
            )
            rows = cur.fetchall()
    except Exception:
        logger.exception("list_threads query error")
        return []

    threads = []
    for row in rows:
        tid = row["thread_id"]
        # 获取每个 thread 的第一条用户消息作为标题
        msgs = get_thread_messages(tid)
        first_user = next((m for m in msgs if m["role"] == "user"), None)
        title = (first_user["content"][:50] + "…") if first_user and len(first_user["content"]) > 50 else (first_user["content"] if first_user else "新对话")
        threads.append({
            "thread_id": tid,
            "title": title,
            "message_count": len(msgs),
        })
    return threads


def delete_thread(thread_id: str) -> bool:
    """删除指定 thread 的所有 checkpoint 数据。"""
    checkpointer = _get_checkpointer()
    try:
        with checkpointer._cursor() as cur:
            cur.execute("DELETE FROM checkpoint_writes WHERE thread_id = %s", (thread_id,))
            cur.execute("DELETE FROM checkpoint_blobs WHERE thread_id = %s", (thread_id,))
            cur.execute("DELETE FROM checkpoints WHERE thread_id = %s", (thread_id,))
        return True
    except Exception:
        logger.exception("delete_thread error")
        return False


def messages_from_chat(messages: List[dict]) -> List[BaseMessage]:
    """将前端格式 [{"role":"user"|"assistant","content":"..."}] 转为 LangChain Message 列表。"""
    out: List[BaseMessage] = []
    for m in messages:
        role = (m.get("role") or "user").lower()
        content = m.get("content") or ""
        if role == "user":
            out.append(HumanMessage(content=content))
        elif role == "assistant":
            out.append(AIMessage(content=content))
    return out


def stream_chat(
        user_message: str,
        history: Optional[List[dict]] = None,
        skills_base: Optional[Path] = None,
        provider: str = "openai",
        model_id: Optional[str] = None,
        api_key: Optional[str] = None,
        thread_id: Optional[str] = None,
) -> Generator[str, None, None]:
    """
    流式对话：根据用户输入与可选历史，迭代产出 SSE 事件行（含 data: 前缀与双换行）。
    事件类型：delta（文本块）、tool_call（工具调用）、done、error。
    当提供 thread_id 时，使用 checkpointer 持久化对话历史，
    此时 history 不再需要前端传递（由 checkpointer 自动恢复）。
    """
    history = history or []
    try:
        agent = get_agent(skills_base=skills_base, provider=provider, model_id=model_id, api_key=api_key)

        # 使用 thread_id 时，只发送当前用户消息，历史由 checkpointer 自动恢复
        # checkpointer 要求必须提供 thread_id，若前端未传则自动生成一个
        import uuid
        effective_thread_id = thread_id or str(uuid.uuid4())
        config = {"configurable": {"thread_id": effective_thread_id}}

        if thread_id:
            # 有 thread_id：历史由 checkpointer 管理，只发当前消息
            state = {"messages": [HumanMessage(content=user_message)]}
        else:
            # 无 thread_id（兜底）：带上前端传来的历史
            messages_lc = messages_from_chat(history)
            messages_lc.append(HumanMessage(content=user_message))
            state = {"messages": messages_lc}

        last_content = ""
        for chunk in agent.stream(state, config=config, stream_mode="values"):
            state = chunk
            latest = (chunk.get("messages") or [])[-1]
            if not isinstance(latest, AIMessage):
                continue
            new_content = latest.content or ""
            if new_content:
                # 计算增量内容（不 strip，保留原始格式）
                if new_content.startswith(last_content):
                    delta = new_content[len(last_content):]
                else:
                    delta = new_content
                last_content = new_content
                if delta:
                    payload = json.dumps({"type": "delta", "content": delta}, ensure_ascii=False)
                    yield f"data: {payload}\n\n"
            tool_calls = getattr(latest, "tool_calls", None) or []
            for tc in tool_calls:
                name = tc.get("name") or ""
                args = tc.get("args") or {}
                payload = json.dumps({"type": "tool_call", "name": name, "args": args}, ensure_ascii=False)
                yield f"data: {payload}\n\n"

        yield "data: {\"type\":\"done\"}\n\n"
    except Exception as e:
        logger.exception("stream_chat error")
        payload = json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False)
        yield f"data: {payload}\n\n"
