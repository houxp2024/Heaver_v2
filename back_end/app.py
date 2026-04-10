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

import tempfile
import logging

from back_end.chat_agent import stream_chat, list_threads, get_thread_messages, delete_thread, reload_skills
from langchain_main import _WORKSPACE_PATH
from agent_skills import discover_skills_from_dirs
from agent_skills.validator import validate
from agent_skills.parser import find_skill_md, load_metadata

logger = logging.getLogger(__name__)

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


# ========================================
# Skills 管理 API
# ========================================

# Skills 扫描目录（与 agent_skills.config 一致）
_SKILLS_DIRS = ["skills", "mcp_skills"]

# 暂存区状态
_staging: dict = {
    "pending_uploads": {},    # {skill_name: temp_dir_path}
    "pending_deletes": set(),  # {skill_name, ...}
}


def _get_all_real_skills() -> list[dict]:
    """扫描真实 skills 目录，返回 [{name, description, source_dir, path}]。"""
    result = []
    seen = set()
    for subdir in _SKILLS_DIRS:
        skills_dir = _ROOT / subdir
        if not skills_dir.is_dir():
            continue
        for entry in sorted(skills_dir.iterdir()):
            if not entry.is_dir() or entry.name.startswith(".") or entry.name.startswith("_"):
                continue
            if entry.name in seen:
                continue
            seen.add(entry.name)
            # 尝试读取元数据
            desc = ""
            skill_md = find_skill_md(entry)
            if skill_md:
                try:
                    props = load_metadata(skill_md)
                    desc = props.description or ""
                except Exception:
                    pass
            result.append({
                "name": entry.name,
                "description": desc,
                "source_dir": subdir,
                "path": f"{subdir}/{entry.name}",
            })
    return result


@app.get("/api/skills")
async def list_skills():
    """获取合并后的 skills 列表（真实 + 暂存状态标记）。"""
    try:
        real_skills = _get_all_real_skills()
        merged = []

        for s in real_skills:
            if s["name"] in _staging["pending_deletes"]:
                s["status"] = "pending_delete"
            else:
                s["status"] = "existing"
            merged.append(s)

        # 追加 pending_uploads
        for name, temp_dir in _staging["pending_uploads"].items():
            desc = ""
            skill_md = find_skill_md(Path(temp_dir))
            if skill_md:
                try:
                    props = load_metadata(skill_md)
                    desc = props.description or ""
                except Exception:
                    pass
            merged.append({
                "name": name,
                "description": desc,
                "source_dir": "",
                "path": "",
                "status": "pending_add",
            })

        has_pending = bool(_staging["pending_uploads"] or _staging["pending_deletes"])
        return {"skills": merged, "has_pending": has_pending}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list skills: {e}")


@app.get("/api/skills/{name}/files")
async def list_skill_files(name: str, subpath: str = ""):
    """浏览某个 skill 内的文件列表。"""
    try:
        # 先检查暂存区
        if name in _staging["pending_uploads"]:
            skill_dir = Path(_staging["pending_uploads"][name])
        else:
            # 在真实目录中查找
            skill_dir = None
            for subdir in _SKILLS_DIRS:
                candidate = _ROOT / subdir / name
                if candidate.is_dir():
                    skill_dir = candidate
                    break
            if not skill_dir:
                raise HTTPException(status_code=404, detail=f"Skill '{name}' not found")

        target = (skill_dir / subpath).resolve() if subpath else skill_dir.resolve()
        # 安全检查
        try:
            target.relative_to(skill_dir.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        if not target.exists():
            raise HTTPException(status_code=404, detail="Path not found")

        items = []
        if target.is_dir():
            for item in sorted(target.iterdir()):
                if item.name.startswith("."):
                    continue
                try:
                    stat = item.stat()
                    items.append({
                        "name": item.name,
                        "path": str(item.relative_to(skill_dir)),
                        "type": "directory" if item.is_dir() else "file",
                        "size": stat.st_size if item.is_file() else None,
                    })
                except (OSError, PermissionError):
                    continue

        return {"skill_name": name, "subpath": subpath, "items": items}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list skill files: {e}")


# 允许预览的文本文件扩展名
_PREVIEWABLE_EXTS = {
    ".md", ".txt", ".py", ".js", ".ts", ".json", ".yaml", ".yml",
    ".html", ".css", ".sh", ".bash", ".toml", ".cfg", ".ini", ".xml",
    ".csv", ".log", ".env", ".gitignore", ".dockerfile",
}
_MAX_PREVIEW_SIZE = 512 * 1024  # 512 KB


@app.get("/api/skills/{name}/preview")
async def preview_skill_file(name: str, file: str):
    """预览 skill 内某个文件的文本内容（只读，不执行）。"""
    try:
        # 定位 skill 目录
        if name in _staging["pending_uploads"]:
            skill_dir = Path(_staging["pending_uploads"][name])
        else:
            skill_dir = None
            for subdir in _SKILLS_DIRS:
                candidate = _ROOT / subdir / name
                if candidate.is_dir():
                    skill_dir = candidate
                    break
            if not skill_dir:
                raise HTTPException(status_code=404, detail=f"Skill '{name}' not found")

        target = (skill_dir / file).resolve()
        # 安全检查
        try:
            target.relative_to(skill_dir.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        if not target.is_file():
            raise HTTPException(status_code=404, detail="File not found")

        # 检查文件扩展名是否可预览
        ext = target.suffix.lower()
        # 无扩展名的特殊文件（如 Dockerfile、Makefile）也允许
        is_previewable = ext in _PREVIEWABLE_EXTS or ext == "" or target.name.upper() in {
            "DOCKERFILE", "MAKEFILE", "LICENSE", "README",
        }
        if not is_previewable:
            return {
                "skill_name": name,
                "file": file,
                "previewable": False,
                "reason": f"不支持预览此文件类型 ({ext})",
            }

        # 检查文件大小
        size = target.stat().st_size
        if size > _MAX_PREVIEW_SIZE:
            return {
                "skill_name": name,
                "file": file,
                "previewable": False,
                "reason": f"文件过大 ({size} bytes)，超过预览限制",
            }

        # 读取文件内容
        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return {
                "skill_name": name,
                "file": file,
                "previewable": False,
                "reason": "文件不是有效的 UTF-8 文本",
            }

        return {
            "skill_name": name,
            "file": file,
            "previewable": True,
            "content": content,
            "size": size,
            "extension": ext or target.name,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"预览失败: {e}")


@app.get("/api/skills/{name}/download")
async def download_skill_file(name: str, file: str = ""):
    """下载 skill 内的某个文件。"""
    try:
        if name in _staging["pending_uploads"]:
            skill_dir = Path(_staging["pending_uploads"][name])
        else:
            skill_dir = None
            for subdir in _SKILLS_DIRS:
                candidate = _ROOT / subdir / name
                if candidate.is_dir():
                    skill_dir = candidate
                    break
            if not skill_dir:
                raise HTTPException(status_code=404, detail=f"Skill '{name}' not found")

        if not file:
            # 下载整个 skill 文件夹为 zip
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for item in skill_dir.rglob('*'):
                    if item.is_file():
                        arcname = item.relative_to(skill_dir)
                        zipf.write(item, arcname)
            zip_buffer.seek(0)
            return StreamingResponse(
                io.BytesIO(zip_buffer.getvalue()),
                media_type="application/zip",
                headers={"Content-Disposition": f'attachment; filename="{name}.zip"'}
            )

        target = (skill_dir / file).resolve()
        try:
            target.relative_to(skill_dir.resolve())
        except ValueError:
            raise HTTPException(status_code=403, detail="Access denied")

        if not target.is_file():
            raise HTTPException(status_code=404, detail="File not found")

        return FileResponse(path=target, filename=target.name, media_type="application/octet-stream")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to download: {e}")


@app.post("/api/skills/upload")
async def upload_skill(file: UploadFile = File(...)):
    """上传 skill zip 包到暂存区。"""
    try:
        if not file.filename or not file.filename.endswith(".zip"):
            raise HTTPException(status_code=400, detail="请上传 .zip 格式的文件")

        # 创建临时目录
        temp_base = tempfile.mkdtemp(prefix="skill_staging_")
        temp_path = Path(temp_base)

        # 解压 zip
        content = await file.read()
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            zf.extractall(temp_path)

        # 找到 skill 目录（可能在根或在子目录中）
        skill_dir = temp_path
        # 如果解压后只有一个子目录，进入该子目录
        children = [c for c in temp_path.iterdir() if c.is_dir() and not c.name.startswith(".")]
        if len(children) == 1 and not (temp_path / "SKILL.md").exists():
            skill_dir = children[0]

        # 校验 SKILL.md 存在
        errors = validate(skill_dir)
        if errors:
            shutil.rmtree(temp_base, ignore_errors=True)
            raise HTTPException(status_code=400, detail=f"Skill 校验失败: {'; '.join(errors)}")

        # 读取元数据获取 skill 名称
        skill_md = find_skill_md(skill_dir)
        if not skill_md:
            shutil.rmtree(temp_base, ignore_errors=True)
            raise HTTPException(status_code=400, detail="未找到 SKILL.md 文件")

        try:
            props = load_metadata(skill_md)
            skill_name = props.name
        except Exception as e:
            shutil.rmtree(temp_base, ignore_errors=True)
            raise HTTPException(status_code=400, detail=f"SKILL.md 解析失败: {e}")

        # 检查名称冲突（与已有 skill 重名时视为替换）
        if skill_name in _staging["pending_uploads"]:
            # 清理旧的暂存
            old_path = _staging["pending_uploads"][skill_name]
            shutil.rmtree(old_path, ignore_errors=True)

        _staging["pending_uploads"][skill_name] = str(skill_dir)
        # 如果之前标记了删除，取消删除标记
        _staging["pending_deletes"].discard(skill_name)

        logger.info("Skill '%s' 已上传到暂存区: %s", skill_name, skill_dir)
        return {
            "success": True,
            "skill_name": skill_name,
            "description": props.description or "",
            "status": "pending_add",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"上传失败: {e}")


@app.delete("/api/skills/{name}")
async def delete_skill(name: str):
    """标记某个 skill 为待删除（加入暂存区）。"""
    try:
        # 检查是否是暂存区中的 pending_add
        if name in _staging["pending_uploads"]:
            temp_path = _staging["pending_uploads"].pop(name)
            shutil.rmtree(temp_path, ignore_errors=True)
            return {"success": True, "skill_name": name, "action": "removed_from_staging"}

        # 检查是否存在于真实目录
        found = False
        for subdir in _SKILLS_DIRS:
            if (_ROOT / subdir / name).is_dir():
                found = True
                break
        if not found:
            raise HTTPException(status_code=404, detail=f"Skill '{name}' not found")

        _staging["pending_deletes"].add(name)
        return {"success": True, "skill_name": name, "action": "marked_for_deletion"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除标记失败: {e}")


@app.post("/api/skills/staging/apply")
async def apply_staging():
    """应用暂存区变更到真实 skills 目录，然后触发 Agent 热重载。"""
    try:
        applied_deletes = []
        applied_uploads = []

        # 1. 执行删除
        for name in list(_staging["pending_deletes"]):
            for subdir in _SKILLS_DIRS:
                target = _ROOT / subdir / name
                if target.is_dir():
                    shutil.rmtree(target)
                    applied_deletes.append(name)
                    logger.info("已删除 Skill: %s/%s", subdir, name)
                    break
            _staging["pending_deletes"].discard(name)

        # 2. 执行上传（复制到 skills/ 目录）
        dest_dir = _ROOT / "skills"
        dest_dir.mkdir(exist_ok=True)

        for name, temp_dir in list(_staging["pending_uploads"].items()):
            target = dest_dir / name
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(temp_dir, target)
            applied_uploads.append(name)
            logger.info("已安装 Skill: skills/%s", name)
            # 清理暂存
            # temp_dir 可能是子目录，找到其父临时目录来清理
            shutil.rmtree(temp_dir, ignore_errors=True)

        _staging["pending_uploads"].clear()
        _staging["pending_deletes"].clear()

        # 3. 触发 Agent 热重载
        skill_count = reload_skills(skills_base=_ROOT)

        return {
            "success": True,
            "applied_deletes": applied_deletes,
            "applied_uploads": applied_uploads,
            "total_skills": skill_count,
        }
    except Exception as e:
        logger.exception("apply_staging error")
        raise HTTPException(status_code=500, detail=f"应用变更失败: {e}")


@app.post("/api/skills/staging/discard")
async def discard_staging():
    """丢弃所有暂存区变更。"""
    try:
        # 清理上传的临时文件
        for name, temp_dir in _staging["pending_uploads"].items():
            shutil.rmtree(temp_dir, ignore_errors=True)

        _staging["pending_uploads"].clear()
        _staging["pending_deletes"].clear()

        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"丢弃变更失败: {e}")
