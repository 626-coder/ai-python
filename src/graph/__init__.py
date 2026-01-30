"""
工作流（LangGraph）模块。

对外主要暴露：
- `build_analysis_workflow()`：构建并返回编译后的工作流应用
"""

from __future__ import annotations

from .builder import build_analysis_workflow

__all__ = ["build_analysis_workflow"]

