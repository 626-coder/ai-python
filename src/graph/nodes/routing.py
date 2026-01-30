# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
路由阶段节点（意图分类/兜底处理）。
"""

from __future__ import annotations

import json
from typing import Optional

from langgraph.types import Command

from graph.dependencies import GraphServices
from utils.prompts import CLASSIFY_INTENT_PROMPT


def _render_prompt(template: str, **kwargs) -> str:
    """安全渲染提示词：仅替换指定占位符，避免示例 JSON 的花括号被误解析。"""
    rendered = template
    for key, value in kwargs.items():
        rendered = rendered.replace("{" + key + "}", str(value))
    return rendered


def classify_intent(state, services: Optional[GraphServices] = None):
    """意图分类节点。"""
    user_question = state.get("user_question", "")
    history = state.get("history", {}) or {}

    prompt = _render_prompt(CLASSIFY_INTENT_PROMPT, history=history, user_question=user_question)
    llm = (services.get_llm("basic") if services else None) or None
    if llm is None:
        from llms.llm import get_llm_by_type  # 延迟导入避免循环依赖

        llm = get_llm_by_type("basic")

    response = llm.invoke(prompt)
    response_text = response.content.strip()

    try:
        cleaned_response = response_text.strip()
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:-3].strip()
        result = json.loads(cleaned_response)

        type_result = result.get("type", "")
        new_question = result.get("newQuestion", "")

        if not type_result:
            for key, value in result.items():
                if "type" in key.lower():
                    type_result = value
                elif "newquestion" in key.lower():
                    new_question = value
    except Exception as e:
        print(f"JSON解析失败: {e}")
        print(f"原始响应: {response_text}")
        type_result = "other"
        new_question = ""

    return Command(update={"type": type_result, "newQuestion": new_question, "intent_category": type_result})


def handle_other_type(state, services: Optional[GraphServices] = None):
    """处理非分析类请求（兜底）。"""
    _ = services
    return Command(
        update={
            "response": "抱歉，我暂时无法处理这类请求。你可以尝试询问与财务分析相关的问题。",
        }
    )

