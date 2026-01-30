# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
FastAPI Web 应用入口
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import src
from web.controllers.analysis_controller import router as analysis_router


def create_app() -> FastAPI:
    """创建 FastAPI 实例并注册路由（app.py 仅作为 Web 启动入口）。"""
    app = FastAPI()

    # 静态资源与模板：使用包内路径，确保 `pip install` 后也能运行
    pkg_dir = Path(src.__file__).resolve().parent
    static_dir = pkg_dir / "web" / "static"
    templates_dir = pkg_dir / "web" / "templates"

    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    app.state.templates = Jinja2Templates(directory=str(templates_dir))

    # 注册控制器路由
    app.include_router(analysis_router)
    return app


app = create_app()


def main():
    """本地启动入口。"""
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8002)


if __name__ == "__main__":
    main()

