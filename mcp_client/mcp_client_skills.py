import asyncio
import json
import logging
import os
from datetime import timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import AsyncExitStack

from langchain_openai import ChatOpenAI
from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client
from openai import AzureOpenAI, OpenAI
from dotenv import load_dotenv

from .mcp_config_loader import load_mcp_config, mcp_config_to_client_list

load_dotenv()


class MCPClient:
    def __init__(self, server_config):
        # Initialize session and client objects
        self.server_config = server_config
        self.sessions: dict = {}
        self.available_tools = []

        self.exit_stack = AsyncExitStack()

        # self.api_key = os.getenv("AZURE_OPENAI_API_KEY")
        # self.azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        # self.model = os.getenv("AZURE_DEPLOYMENT_NAME")
        # self.api_version = os.getenv("AZURE_API_VERSION")
        # self.client = AzureOpenAI(
        #     api_key=self.api_key,
        #     api_version=self.api_version,
        #     azure_endpoint=self.azure_endpoint
        # )

        self.api_key = os.getenv("QWEN_API_KEY")
        self.base_url = os.getenv("QWEN_BASE_URL")
        self.model = os.getenv("QWEN_DEFAULT_MODEL")
        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        self.tool_execute_flag = False

    async def connect_to_servers(self):
        """Connect to an MCP server"""

        try:
            for server in self.server_config:
                if server["transport_type"] == "sse":
                    print("📡 Opening SSE transport connection")
                    print(server)
                    read_stream, write_stream = await self.exit_stack.enter_async_context(
                        sse_client(server["url"], timeout=timedelta(seconds=60)))

                elif server["transport_type"] == "streamable-http":
                    print("📡 Opening StreamableHTTP transport connection")
                    print(server)
                    read_stream, write_stream, _ = await self.exit_stack.enter_async_context(
                        streamablehttp_client(server["url"], timeout=timedelta(seconds=60)))

                elif server["transport_type"] == "stdio":
                    print("📡 Opening stdio transport connection")
                    print(server)
                    current_path = Path(__file__).parent.resolve()
                    server_path = os.path.join(current_path, server["url"])

                    server_params = StdioServerParameters(
                        command="python",
                        args=[server_path],
                        env=None
                    )
                    read_stream, write_stream = await self.exit_stack.enter_async_context(stdio_client(server_params))

                else:
                    print("Invalid transport type")
                    return

                session = await self.exit_stack.enter_async_context(ClientSession(read_stream, write_stream))

                self.sessions[server["server_name"]] = session

        except Exception as e:
            print(f"❌ Failed to connect: {e}")
            import traceback
            traceback.print_exc()

    async def get_single_server_tools(self, server_name):

        session = self.sessions[server_name]

        await session.initialize()

        response = await session.list_tools()

        single_session_tools = [{
            "type": "function",
            "function": {
                "name": f"{server_name}__{tool.name}",
                "description": tool.description,
                "parameters": tool.inputSchema
            }
        } for tool in response.tools]

        return single_session_tools

    async def get_all_tools(self):
        for server_name in self.sessions:
            single_server_tools = await self.get_single_server_tools(server_name)
            self.available_tools.extend(single_server_tools)

        print("所有可用工具：\n", self.available_tools)

    async def summarize_mcp_server(self, server_name: str):
        print("正在获取MCP服务器信息...")
        single_server_tools = await self.get_single_server_tools(server_name)

        system_prompt = """你需要将你当前可用的tools进行一个功能概括
            # 说明
            输出中应该包括两个部分的内容: 单个tool功能概括和mcp_server整体功能功能概括

            ## 单个tool功能概括 
            ### 输出格式: {"tool_name": "工具名称","tool_description": "工具介绍"};

            ## mcp_server整体功能概括(综合每个tool功能概括)
            ### 输出格式: {"mcp_server_name": "mcp服务名称","server_description": "服务介绍"}

            # 最终输出格式要求
            ## json格式，不输出思考过程，不输出其他无关内容，不使用```json```包裹json输出，直接输出符合以下json schema的内容
            {
                "mcp_server_name": "mcp服务名称",
                "server_description": "服务介绍",
                "tools": [
                {
                    "tool_name": "工具名称",
                    "tool_description": "工具介绍"
                },
                {
                    "tool_name": "工具名称",
                    "tool_description": "工具介绍"
                },
                ...
                ]
            }
            """
        print("正在描述mcp服务器功能")

        messages = [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": "对你当前可用的tools进行功能概括"
            }
        ]

        openai_response = self.client.chat.completions.create(model=self.model,
                                                              tools=single_server_tools,
                                                              messages=messages
                                                              )
        try:
            result = json.loads(openai_response.choices[0].message.content)
            return result

        except Exception as e:
            print(f"❌ Failed to parse JSON: {e}")
            print(openai_response.choices[0].message.content)
            return "❌ Failed to parse JSON"

    async def call_tools_with_reasoning(
            self,
            chat_history: List[Dict[str, Any]] = None
    ):
        if not self.sessions:
            raise RuntimeError("MCP session not initialized")
        messages = (chat_history or []).copy()

        system_prompt = f"""
        你是一个专业且严谨的助手，你需要根据用户的问题，进行合适的工具调用。
        """
        system_message = {"role": "system", "content": system_prompt}
        messages = [system_message] + messages

        final_response_parts = []

        while True:
            openai_response = await asyncio.to_thread(
                self.client.chat.completions.create,
                model=self.model,
                messages=messages,
                tools=self.available_tools,
                tool_choice="auto"
            )

            output = openai_response.choices[0].message
            print(output)
            messages.append(output)

            tool_calls = getattr(output, 'tool_calls', None) or []
            if not tool_calls:
                final_response_parts.append(output.content or "")
                break

            for tool_call in tool_calls:
                server_tool_name = tool_call.function.name
                session_name = server_tool_name.split("__")[0]
                tool_name = server_tool_name.split("__")[1]
                logging.info(f"正在调用工具：{tool_name} by {session_name}")

                try:
                    tool_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError as e:
                    error_msg = f"Invalid JSON: {e}"
                    messages.append({
                        "role": "tool",
                        "content": error_msg,
                        "tool_call_id": tool_call.id
                    })
                    final_response_parts.append(f"[参数错误: {error_msg}]")
                    continue

                try:
                    result = await asyncio.wait_for(
                        self.sessions[session_name].call_tool(tool_name, tool_args),
                        timeout=60.0
                    )
                    tool_result_content = result.content[0].text if hasattr(result,
                                                                            'content') and result.content else str(
                        result)
                except asyncio.TimeoutError:
                    tool_result_content = "Tool execution timeout"
                except Exception as e:
                    tool_result_content = f"Tool failed: {str(e)}"

                messages.append({
                    "role": "tool",
                    "content": tool_result_content,
                    "tool_call_id": tool_call.id
                })

                final_response_parts.append({
                    "tool_message": {"session_name": session_name,
                                     "tool_name": tool_name,
                                     "tool_result": tool_result_content}
                })

        return final_response_parts

    async def cleanup(self):
        """Clean up resources"""
        await self.exit_stack.aclose()

    async def work(self, chat_history):
        try:
            await self.connect_to_servers()
            await self.get_all_tools()
            mcp_response = await self.call_tools_with_reasoning(chat_history=chat_history)
            return mcp_response
        except Exception as e:
            logging.error(f"MCP执行失败: {e}")
            return "MCP执行失败"
        finally:
            await self.cleanup()

    async def summarize_work(self):
        try:
            await self.connect_to_servers()
            for server_name in self.sessions:
                mcp_response = await self.summarize_mcp_server(server_name)
                # print(mcp_response)
                return mcp_response
        except Exception as e:
            logging.error(f"MCP 启动失败: {e}")
            return "MCP 启动失败"
        finally:
            await self.cleanup()


def _format_mcp_response(parts: list) -> str:
    """将 call_tools_with_reasoning 返回的 parts 格式化为单一字符串。"""
    out = []
    for p in parts:
        if isinstance(p, str):
            out.append(p)
        elif isinstance(p, dict) and "tool_message" in p:
            tm = p["tool_message"]
            out.append(f"[{tm.get('tool_name', '')}] {tm.get('tool_result', '')}")
    return "\n".join(out).strip() or "MCP 执行完成，无文本输出。"


def execute_mcp_request(
        server_name: str,
        user_request: str,
        config_path: Optional[Path] = None,
) -> str:
    """
    对单个 MCP 服务器执行一次用户请求（子任务方式）：建连 → 获取 tools → 推理+调用 → 关闭。

    供「MCP 技能」执行时调用：读取 mcp_config.json，仅连接指定 server，将 user_request
    作为用户消息进行 call_tools_with_reasoning，返回格式化后的结果字符串。

    Args:
        server_name: mcp_config.json 中的 server_name。
        user_request: 用户请求内容，将作为单条 user 消息传入推理循环。
        config_path: mcp_config.json 路径，默认项目根下 mcp_config.json。

    Returns:
        执行结果的文本摘要。
    """
    if config_path is None:
        config_path = Path(__file__).resolve().parent.parent / "mcp_config.json"
    config_path = Path(config_path)
    raw_config = load_mcp_config(config_path)
    server_config = mcp_config_to_client_list(raw_config, server_names=[server_name])
    if not server_config:
        return f"错误：在 mcp_config.json 中未找到 server_name 为 '{server_name}' 的配置。"
    client = MCPClient(server_config)
    chat_history = [{"role": "user", "content": user_request}]

    async def _run() -> str:
        try:
            result = await client.work(chat_history=chat_history)
            if isinstance(result, str):
                return result
            return _format_mcp_response(result)
        except Exception as e:
            logging.exception("execute_mcp_request 失败")
            return f"MCP 执行失败: {e}"

    return asyncio.run(_run())


async def main():
    project_path = Path(__file__).parent.parent
    with open(project_path / "mcp_config.json", "r") as f:
        server_config = json.load(f)

    client = MCPClient(server_config)

    response = await client.summarize_work()

    print(response)


if __name__ == "__main__":
    asyncio.run(main())
