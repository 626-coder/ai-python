# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
工作流状态定义（AnalysisState）。

说明：
- 该状态在各节点间流转；字段尽量显式声明，便于维护与测试。
"""

from __future__ import annotations

from typing import Dict, List, Optional, TypedDict


class InterventionOption(TypedDict, total=False):
    value: str
    label: str
    similarity_score: float
    metric: Dict


class InterventionItem(TypedDict, total=False):
    key: str
    label: str
    options: List[InterventionOption]
    # 维度修正场景的元信息
    index: str
    dimension: str
    invalid_values: List[str]
    # 指标选择场景的元信息
    slot: int
    query_index_name: str


class InterventionRequest(TypedDict, total=False):
    kind: str  # metric_choice | dimension_value_fix
    title: str
    message: str
    items: List[InterventionItem]
    resume_node: str


class AnalysisState(TypedDict, total=False):
    # ===== 输入信息 =====
    user_question: str  # 用户问题
    prompt: str  # 提示词（可选）
    history: Optional[Dict]  # 背景信息（统一为 dict；无则 None/{}）
    chat_session_id: Optional[str]  # 会话ID
    trace_id: Optional[str]  # 链路追踪ID（用于节点日志串联）

    # ===== 意图分类 =====
    intent_category: Optional[str]
    type: Optional[str]
    newQuestion: Optional[str]

    # ===== 指标提取/匹配 =====
    index: Optional[List[str]]
    matched_metrics: Optional[List[Dict]]

    # ===== 维度查询/参数提取 =====
    available_dimensions: Optional[Dict[str, List[str]]]
    analysis_params: Optional[List[Dict]]
    dimension_members: Optional[Dict[str, Dict[str, List[str]]]]
    extracted_dimension_values: Optional[List[Dict]]
    validated_dimensions: Optional[Dict[str, bool]]

    # ===== 取数/生成 =====
    metric_data: Optional[Dict]
    analysis: Optional[Dict]
    echarts: Optional[Dict]

    # ===== 节点状态管理 =====
    node_status: Optional[Dict[str, Dict]]
    error: Optional[str]

    # ===== 人工干预 =====
    invalid_dimension_items: Optional[List[Dict]]
    intervention: Optional[InterventionRequest]
    intervention_result: Optional[Dict]

    # ===== 其他类型兜底 =====
    response: Optional[str]

