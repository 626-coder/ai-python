# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
提取阶段节点（指标/参数/维度值提取）。
"""

from __future__ import annotations

import json
from typing import Optional

from langgraph.types import Command

from graph.dependencies import GraphServices
from utils.prompts import (
    EXTRACT_ANALYSIS_PARAMS_PROMPT,
    EXTRACT_DIMENSION_VALUES_PROMPT,
    EXTRACT_METRICS_PROMPT,
)


def _render_prompt(template: str, **kwargs) -> str:
    """安全渲染提示词：仅替换指定占位符，避免被 `str.format` 误解析示例 JSON 的花括号。"""
    rendered = template
    for key, value in kwargs.items():
        rendered = rendered.replace("{" + key + "}", str(value))
    return rendered


def extract_metrics(state, services: Optional[GraphServices] = None):
    """指标提取节点。"""
    question_to_analyze = state.get("newQuestion", "") or state.get("user_question", "")
    llm = services.get_llm("basic") if services else None
    if llm is None:
        from llms.llm import get_llm_by_type  # 延迟导入避免循环依赖

        llm = get_llm_by_type("basic")

    prompt = _render_prompt(EXTRACT_METRICS_PROMPT, question_to_analyze=question_to_analyze)
    response = llm.invoke(prompt)
    response_text = response.content.strip()

    try:
        result = json.loads(response_text)
        metrics = result.get("index", [])
    except Exception:
        metrics = []

    return Command(update={"index": metrics})


def extract_analysis_params(state, services: Optional[GraphServices] = None):
    """分析参数提取节点。"""
    user_question = state.get("user_question", "")
    new_question = state.get("newQuestion", "")
    matched_metrics = state.get("matched_metrics", [])
    available_dimensions = state.get("available_dimensions", [])

    question_to_analyze = new_question or user_question

    index_name = ""
    if matched_metrics and isinstance(matched_metrics, list) and isinstance(matched_metrics[0], dict):
        index_name = matched_metrics[0].get("name", "") or matched_metrics[0].get("index_name", "")

    dimensions_str = str(available_dimensions) if available_dimensions else "[]"
    llm = services.get_llm("basic") if services else None
    if llm is None:
        from llms.llm import get_llm_by_type  # 延迟导入避免循环依赖

        llm = get_llm_by_type("basic")

    prompt = _render_prompt(
        EXTRACT_ANALYSIS_PARAMS_PROMPT,
        question_to_analyze=question_to_analyze,
        index_name=index_name,
        dimensions_str=dimensions_str,
    )

    response = llm.invoke(prompt)
    response_text = response.content.strip()

    try:
        cleaned_response = response_text.strip()
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:-3].strip()
        result = json.loads(cleaned_response)
    except Exception as e:
        print(f"JSON解析失败: {e}")
        print(f"原始响应: {response_text}")
        result = []

    return Command(update={"analysis_params": result})


def extract_dimension_values(state, services: Optional[GraphServices] = None):
    """维度成员值提取节点。"""
    user_question = state.get("user_question", "")
    new_question = state.get("newQuestion", "")
    available_dimensions_dict = state.get("available_dimensions", {})
    dimension_members_dict = state.get("dimension_members", {})
    analysis_params = state.get("analysis_params", [])

    question_to_analyze = new_question or user_question
    dimension_str = str(available_dimensions_dict) if available_dimensions_dict else "{}"

    llm = services.get_llm("basic") if services else None
    if llm is None:
        from llms.llm import get_llm_by_type  # 延迟导入避免循环依赖

        llm = get_llm_by_type("basic")

    prompt = _render_prompt(
        EXTRACT_DIMENSION_VALUES_PROMPT,
        question_to_analyze=question_to_analyze,
        dimension_str=dimension_str,
    )

    response = llm.invoke(prompt)
    response_text = response.content.strip()

    try:
        cleaned_response = response_text.strip()
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:-3].strip()
        result = json.loads(cleaned_response)
    except Exception as e:
        print(f"JSON解析失败: {e}")
        print(f"原始响应: {response_text}")
        result = []

    statistics_dimensions = []
    if analysis_params and isinstance(analysis_params, list):
        for param in analysis_params:
            if isinstance(param, dict) and "statistics_dimension" in param:
                stats_dims = param.get("statistics_dimension", [])
                if isinstance(stats_dims, list):
                    statistics_dimensions.extend(stats_dims)
    statistics_dimensions = list(set(statistics_dimensions))

    if result and isinstance(result, list):
        for item in result:
            if isinstance(item, dict) and "parameter" in item:
                parameters = item.get("parameter", [])
                if isinstance(parameters, list):
                    for param in parameters:
                        if isinstance(param, dict):
                            for stat_dim in statistics_dimensions:
                                if stat_dim in param:
                                    del param[stat_dim]

    # 保留 dimension_members_dict，后续可用于更精细的 prompt 拼接
    _ = dimension_members_dict

    return Command(update={"extracted_dimension_values": result})

