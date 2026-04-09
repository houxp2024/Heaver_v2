"""
FastAPI 聊天后端：流式接口为主，静态托管 chat_ui。
启动方式（需在项目根目录执行）:
    python -m uvicorn back_end.app:app --host 0.0.0.0 --port 8000
    或: python run_chat_server.py
"""

import sys
from pathlib import Path

# 确保项目根在 path 中，便于 back_end 内模块导入 langchain_main
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import json
import os
import shutil
import zipfile
import io
from typing import List, Optional

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from back_end.chat_agent import stream_chat, list_threads, get_thread_messages, delete_thread
from langchain_main import _WORKSPACE_PATH

app = FastAPI(title="Skills 智能体聊天", description="流式对话接口")

# 静态前端：chat_ui 放在项目根下
_CHAT_UI = _ROOT / "chat_ui"
if _CHAT_UI.is_dir():
    app.mount("/assets", StaticFiles(directory=_CHAT_UI), name="assets")


class StreamRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户输入")
    history: list[dict] = Field(default_factory=list, description="此前轮次 [{\"role\":\"user\"|\"assistant\",\"content\":\"...\"}]")
    thread_id: Optional[str] = Field(None, description="对话线程 ID，用于 checkpoint 持久化会话")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: list[dict] = Field(default_factory=list)


class MCPServerConfig(BaseModel):
    server_name: str = Field(..., description="MCP 服务器名称")
    transport_type: str = Field("streamable-http", description="传输类型: streamable-http, sse, stdio")
    url: str = Field(..., description="服务器地址")
    skill_md_path: Optional[str] = Field(None, description="SKILL.md 文件路径")


class MCPConfigRequest(BaseModel):
    servers: List[MCPServerConfig] = Field(default_factory=list, description="MCP 服务器配置列表")


_MCP_CONFIG_PATH = _ROOT / "mcp_config.json"


@app.get("/")
async def root():
    """返回聊天页。"""
    index_path = _CHAT_UI / "index.html"
    if not index_path.is_file():
        raise HTTPException(status_code=404, detail="chat_ui/index.html not found")
    return FileResponse(index_path)


@app.post("/api/chat/stream")
async def chat_stream(body: StreamRequest):
    """流式对话（主接口）：SSE 流，事件类型 delta / tool_call / done / error。"""
    def gen():
        for chunk in stream_chat(
            user_message=body.message,
            history=body.history if body.history else None,
            skills_base=_ROOT,
            thread_id=body.thread_id,
        ):
            yield chunk
    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/chat")
async def chat(body: ChatRequest):
    """非流式对话（备用）：等待完整回复后一次性返回。"""
    full_content = []
    for chunk in stream_chat(
        user_message=body.message,
        history=body.history if body.history else None,
        skills_base=_ROOT,
    ):
        if chunk.startswith("data: "):
            import json
            try:
                data = json.loads(chunk[6:].strip())
                if data.get("type") == "delta":
                    full_content.append(data.get("content", ""))
                elif data.get("type") == "error":
                    raise HTTPException(status_code=500, detail=data.get("message", "Unknown error"))
            except json.JSONDecodeError:
                pass
    return {"reply": "".join(full_content)}


# ========================================
# 对话管理 API（thread_id / checkpoint）
# ========================================

@app.get("/api/threads")
async def api_list_threads():
    """列出所有对话线程。"""
    try:
        threads = list_threads()
        return {"threads": threads}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list threads: {e}")


@app.get("/api/threads/{thread_id}/messages")
async def api_get_thread_messages(thread_id: str):
    """获取指定对话线程的消息历史。"""
    try:
        messages = get_thread_messages(thread_id)
        return {"thread_id": thread_id, "messages": messages}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get messages: {e}")


@app.delete("/api/threads/{thread_id}")
async def api_delete_thread(thread_id: str):
    """删除指定对话线程。"""
    try:
        ok = delete_thread(thread_id)
        if ok:
            return {"success": True, "deleted": thread_id}
        else:
            raise HTTPException(status_code=500, detail="Failed to delete thread")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete thread: {e}")


# ========================================
# MCP 配置管理 API
# ========================================

@app.get("/api/mcp-config")
async def get_mcp_config():
    """获取当前 MCP 服务器配置。"""
    if not _MCP_CONFIG_PATH.exists():
        return {"servers": []}
    try:
        with open(_MCP_CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        return {"servers": config}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取配置失败: {e}")


@app.put("/api/mcp-config")
async def update_mcp_config(body: MCPConfigRequest):
    """更新 MCP 服务器配置。"""
    try:
        config_list = [s.model_dump(exclude_none=True) for s in body.servers]
        with open(_MCP_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config_list, f, ensure_ascii=False, indent=2)
        return {"success": True, "servers": config_list}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存配置失败: {e}")


# ========================================
# Workspace 文件管理 API
# ========================================

def _resolve_workspace_path(path: str) -> Path:
    """解析并验证 workspace 路径，防止目录遍历攻击。"""
    # 先基于 workspace 构建完整路径，再规范化
    safe_path = (_WORKSPACE_PATH / path).resolve()
    # 确保路径在 workspace 内
    try:
        safe_path.relative_to(_WORKSPACE_PATH)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied: path outside workspace")
    return safe_path


@app.get("/api/workspace/files")
async def list_workspace_files(path: str = ""):
    """列出 workspace 目录下的文件和文件夹。"""
    try:
        target_path = _WORKSPACE_PATH / path if path else _WORKSPACE_PATH
        target_path = target_path.resolve()
        
        # 安全检查
        try:
            target_path.relative_to(_WORKSPACE_PATH)
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")
        
        if not target_path.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        
        if target_path.is_file():
            # 返回文件信息
            stat = target_path.stat()
            return {
                "type": "file",
                "name": target_path.name,
                "path": str(target_path.relative_to(_WORKSPACE_PATH)),
                "size": stat.st_size,
                "modified": stat.st_mtime
            }
        
        # 列出目录内容
        items = []
        for item in sorted(target_path.iterdir()):
            try:
                stat = item.stat()
                items.append({
                    "name": item.name,
                    "path": str(item.relative_to(_WORKSPACE_PATH)),
                    "type": "directory" if item.is_dir() else "file",
                    "size": stat.st_size if item.is_file() else None,
                    "modified": stat.st_mtime
                })
            except (OSError, PermissionError):
                continue
        
        return {
            "type": "directory",
            "path": str(target_path.relative_to(_WORKSPACE_PATH)) if path else "",
            "items": items
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list files: {e}")


@app.post("/api/workspace/files")
async def upload_workspace_file(path: str = Form(""), file: UploadFile = File(...)):
    """上传文件到 workspace。"""
    try:
        target_dir = _WORKSPACE_PATH / path if path else _WORKSPACE_PATH
        target_dir = target_dir.resolve()
        
        # 安全检查
        try:
            target_dir.relative_to(_WORKSPACE_PATH)
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")
        
        if not target_dir.is_dir():
            raise HTTPException(status_code=400, detail="Target is not a directory")
        
        # 保存文件
        target_file = target_dir / file.filename
        # 防止文件名包含路径分隔符
        target_file = target_dir / Path(file.filename).name
        
        with open(target_file, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        return {
            "success": True,
            "file": {
                "name": target_file.name,
                "path": str(target_file.relative_to(_WORKSPACE_PATH)),
                "size": target_file.stat().st_size
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload file: {e}")


@app.get("/api/workspace/download")
async def download_workspace_file(path: str):
    """下载 workspace 中的文件或文件夹（文件夹打包为 zip）。"""
    try:
        file_path = _resolve_workspace_path(path)
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        if file_path.is_dir():
            # 文件夹打包为 zip
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for item in file_path.rglob('*'):
                    if item.is_file():
                        # 计算相对路径，保持文件夹结构
                        arcname = item.relative_to(file_path)
                        zipf.write(item, arcname)
            zip_buffer.seek(0)
            
            # 使用 StreamingResponse 返回 zip
            return StreamingResponse(
                io.BytesIO(zip_buffer.getvalue()),
                media_type="application/zip",
                headers={
                    "Content-Disposition": f'attachment; filename="{file_path.name}.zip"'
                }
            )
        
        else:
            # 单文件下载
            return FileResponse(
                path=file_path,
                filename=file_path.name,
                media_type="application/octet-stream"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to download: {e}")


@app.delete("/api/workspace/files")
async def delete_workspace_file(path: str):
    """删除 workspace 中的文件或目录。"""
    try:
        target_path = _resolve_workspace_path(path)
        
        if not target_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        
        # 防止删除 workspace 根目录
        if target_path == _WORKSPACE_PATH:
            raise HTTPException(status_code=403, detail="Cannot delete workspace root")
        
        if target_path.is_dir():
            shutil.rmtree(target_path)
        else:
            target_path.unlink()
        
        return {"success": True, "deleted": path}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete: {e}")


@app.post("/api/workspace/dirs")
async def create_workspace_directory(path: str = Form(...)):
    """在 workspace 中创建目录。"""
    try:
        target_path = _resolve_workspace_path(path)
        
        if target_path.exists():
            raise HTTPException(status_code=400, detail="Directory already exists")
        
        target_path.mkdir(parents=True, exist_ok=False)
        
        return {
            "success": True,
            "directory": {
                "name": target_path.name,
                "path": str(target_path.relative_to(_WORKSPACE_PATH))
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create directory: {e}")


@app.get("/api/workspace/info")
async def get_workspace_info():
    """获取 workspace 基本信息。"""
    try:
        total_size = 0
        file_count = 0
        
        for item in _WORKSPACE_PATH.rglob("*"):
            if item.is_file():
                try:
                    total_size += item.stat().st_size
                    file_count += 1
                except (OSError, PermissionError):
                    continue
        
        return {
            "path": str(_WORKSPACE_PATH),
            "file_count": file_count,
            "total_size": total_size
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get workspace info: {e}")
