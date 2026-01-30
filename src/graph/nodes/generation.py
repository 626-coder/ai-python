# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
生成阶段节点（分析生成/图表生成）。
"""

from __future__ import annotations

import json
import re
from typing import Optional

from langgraph.types import Command

from graph.dependencies import GraphServices
from utils.prompts import GENERATE_ANALYSIS_STREAM_PROMPT, GENERATE_ECHARTS_PROMPT


def _render_prompt(template: str, **kwargs) -> str:
    """安全渲染提示词：仅替换指定占位符，避免示例 JSON 的花括号被误解析。"""
    rendered = template
    for key, value in kwargs.items():
        rendered = rendered.replace("{" + key + "}", str(value))
    return rendered


def generate_analysis(state, services: Optional[GraphServices] = None):
    """生成分析结果（流式）。"""
    metric_data = state.get("metric_data", {})
    prompt = _render_prompt(GENERATE_ANALYSIS_STREAM_PROMPT, metric_data=metric_data)
    llm = services.get_llm("basic") if services else None
    if llm is None:
        from llms.llm import get_llm_by_type  # 延迟导入避免循环依赖

        llm = get_llm_by_type("basic")

    print("开始流式生成分析结果...")
    full_response = ""
    for chunk in llm.stream(prompt):
        if hasattr(chunk, "content") and chunk.content:
            full_response += chunk.content
    print()

    return Command(update={"analysis": {"status": "completed", "analysis_result": full_response}})


def generate_echarts(state, services: Optional[GraphServices] = None):
    """生成 echarts JSON 配置。"""
    metric_data = state.get("metric_data", {})
    prompt = _render_prompt(GENERATE_ECHARTS_PROMPT, metric_data=metric_data)
    llm = services.get_llm("basic") if services else None
    if llm is None:
        from llms.llm import get_llm_by_type  # 延迟导入避免循环依赖

        llm = get_llm_by_type("basic")

    print("开始生成echarts配置...")
    response = llm.invoke(prompt)
    echarts_json = response.content.strip()

    json_pattern = r"```json\s*([\s\S]*?)\s*```"
    match = re.search(json_pattern, echarts_json)
    if match:
        echarts_json = match.group(1).strip()

    json.loads(echarts_json)

    return Command(update={"echarts": {"status": "completed", "echarts_json": echarts_json}})

