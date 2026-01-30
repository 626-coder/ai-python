"""
工作流节点集合。

按阶段划分模块（扁平化，避免“一堆只有一个文件的包”）：
- `routing.py`：意图分类与路由
- `extraction.py`：指标/参数/维度值提取
- `query.py`：维度范围/成员/指标取数
- `validation.py`：维度校验与人工干预
- `generation.py`：分析与图表生成
"""

from __future__ import annotations

__all__ = []

