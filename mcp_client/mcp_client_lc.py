import asyncio
import os

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from mcp_client.server_schema import ServerInfo
import logging
from dotenv import load_dotenv

load_dotenv()


class MCPClient:
    def __init__(self, mcp_servers_config):
        self.llm = ChatOpenAI(
            model=os.getenv("QWEN_DEFAULT_MODEL"),
            base_url=os.getenv("OPENAI_BASE_URL"),
            api_key=os.getenv("MY_API_KEY"),
        )

        if isinstance(mcp_servers_config, list):
            mcp_servers_config = {
                f"{s['server_name']}": {"url": s["url"], "transport": s["transport_type"]}
                for s in mcp_servers_config
            }

        self.mcp_servers_config = mcp_servers_config
        self.mcp_client = MultiServerMCPClient(mcp_servers_config)

    async def summarize_mcp_server_structured(self, server_name: str):
        single_server_tools = await self.mcp_client.get_tools(server_name=server_name)

        # 将工具列表整理成文本，供 LLM 概括
        tools_text = "\n".join(
            f"- 工具名: {t.name}, 功能介绍: {t.description}, args_schema: {t.input_schema}"
            for t in single_server_tools
        )

        prompt = f"""请对以下 MCP服务及其工具进行功能概括。

        MCP服务名称: {server_name}

        当前该服务提供的工具列表:
        {tools_text}

        请按要求输出：
        1. mcp_server_name：保持为 "{server_name}"。
        2. server_description：用一两段话概括该 MCP 服务的整体用途与适用场景（何时使用该服务）。
        3. tools：对上面列出的每个工具，给出 tool_name（与上面名称一致）和简短 tool_description（该工具做什么、何时使用）。
        4. 请直接输出json格式，不要输出任何其他内容。
        """

        try:
            structured_llm = self.llm.with_structured_output(
                ServerInfo,
                method="json_schema",
                include_raw=False,
            )
            summary = structured_llm.invoke(prompt)
            summary_json = summary.model_dump()
            return summary_json
        except Exception as e:
            logging.exception("对 %s 进行结构化概括时失败: %s", server_name, e)
            return None

    # async def summarize_all_mcp_servers(self):
    #     for server_name in self.mcp_client.connections:
    #
    #         summary_json = await self.summarize_mcp_server_structured(server_name)
    #
    #         if summary_json:
    #             # 将描述保存到SKILL.md文件中
    #             pass
    #         else:
    #             # 暂时跳过
    #             pass

    async def call_tools_with_reasoning(self, messages: list, server_name: str, tools_name: list) -> str:
        server_tools = await self.mcp_client.get_tools(server_name=server_name)
        tools_needed = []
        for tool_name in tools_name:
            for tool in server_tools:
                if tool.name == tool_name:
                    tools_needed.append(tool)

        if len(tools_needed) == 0:
            logging.error("推荐的工具名称错误")
            tools_needed = server_tools

        system_prompt = f"你是一个助手，帮助用户使用MCP服务。MCP服务包含多个工具，每个工具都有其功能和参数。请根据用户请求，选择合适的工具并给出调用该工具的参数。"

        agent = create_agent(
            model=self.llm,
            tools=tools_needed,
            system_prompt=system_prompt
        )
        response = await agent.ainvoke({"messages": messages})

        ai_message = response["messages"][-1]

        return ai_message.content


if __name__ == "__main__":
    servers_config = {
        "weather": {
            "transport": "streamable-http",
            "url": "http://localhost:8001/mcp"
        }
    }

    mcp_client = MCPClient(servers_config)
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "查一下北京的天气"},
    ]
    result = asyncio.run(mcp_client.call_tools_with_reasoning(messages=messages,
                                                              server_name="weather",
                                                              tools_name=["query_weather"]))
    print(result)
