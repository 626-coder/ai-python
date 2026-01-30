"""
KingdeeAI：面向财务分析/诊断的工作流系统。

本包包含：
- `config`：配置加载与常量
- `llms`：大模型接入与 Provider 适配
- `services`：数据/RAG 等服务抽象
- `graph`：LangGraph 工作流与节点
- `web`：FastAPI Web 应用
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.1.0"

