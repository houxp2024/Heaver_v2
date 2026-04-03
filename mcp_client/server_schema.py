from pydantic import BaseModel, Field
from typing import List


class ToolInfo(BaseModel):
    """MCP工具信息"""
    tool_name: str = Field(description="工具名称")
    tool_description: str = Field(description="工具介绍")


class ServerInfo(BaseModel):
    """MCP服务信息"""
    mcp_server_name: str = Field(description="MCP服务名称")
    server_description: str = Field(description="服务介绍")
    tools: List[ToolInfo] = Field(description="该服务下的工具列表")
