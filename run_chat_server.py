#!/usr/bin/env python3
"""
在项目根目录启动聊天后端（FastAPI + 流式接口）。
    python run_chat_server.py
    python run_chat_server.py --port 8080
"""
import argparse
import sys
from pathlib import Path

# 保证以项目根为 cwd
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def main():
    parser = argparse.ArgumentParser(description="启动 Skills 聊天服务")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址")
    parser.add_argument("--port", type=int, default=8090, help="端口")
    parser.add_argument("--reload", action="store_true", help="开发时自动重载")
    args = parser.parse_args()
    import uvicorn
    uvicorn.run(
        "back_end.app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
