# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
查询阶段节点（指标匹配/维度范围/维度成员/指标取数）。
"""

from __future__ import annotations

from typing import Optional

from langgraph.types import Command

from graph.dependencies import GraphServices
from graph.intervention import build_metric_choice_intervention


def search_metrics_vector(state, services: Optional[GraphServices] = None):
    """指标匹配节点（用 DataService 的相似度作为近似实现）。"""
    indices = state.get("index", [])
    top_metrics = []
    metric_choice_items = []

    if indices and isinstance(indices, list):
        data_service = services.data_service if services else None
        if data_service is None:
            from services.data_service import get_data_service  # 延迟导入避免循环依赖

            data_service = get_data_service()
        for slot, index_name in enumerate(indices):
            current_matches = data_service.search_metrics([index_name])
            if not current_matches or not isinstance(current_matches, list):
                continue

            sorted_matches = sorted(
                current_matches, key=lambda x: x.get("similarity_score", 0), reverse=True
            )
            top_metric = sorted_matches[0]
            top_metrics.append(top_metric)

            top3 = sorted_matches[:3]
            needs = False
            if float(top_metric.get("similarity_score", 0.0) or 0.0) < 0.95:
                needs = True

            if needs:
                options = []
                for m in top3:
                    index_code = m.get("index_code") or m.get("code") or ""
                    index_code = str(index_code).strip()
                    index_title = m.get("index_name") or m.get("name") or ""
                    index_title = str(index_title).strip()
                    score = float(m.get("similarity_score", 0.0) or 0.0)
                    if not index_code:
                        continue
                    options.append(
                        {
                            "value": index_code,
                            "label": f"{index_title}（{index_code}，相似度 {score:.4f}）",
                            "similarity_score": score,
                            "metric": m,
                        }
                    )

                metric_choice_items.append(
                    {
                        "key": f"metric_choice_{slot}",
                        "label": f"未确认指标：{index_name}",
                        "options": options,
                        "slot": int(slot),
                        "query_index_name": str(index_name),
                    }
                )

    updates = {"matched_metrics": top_metrics}
    if metric_choice_items:
        updates["intervention"] = build_metric_choice_intervention(
            items=metric_choice_items, resume_node="query_dimension_range"
        )
        return Command(update=updates, goto="human_intervention")

    updates["intervention"] = None
    return Command(update=updates, goto="query_dimension_range")


def query_dimension_range(state, services: Optional[GraphServices] = None):
    """维度范围查询节点。"""
    _ = services
    matched_metrics = state.get("matched_metrics", [])
    available_dimensions = {}

    if matched_metrics and isinstance(matched_metrics, list):
        for metric in matched_metrics:
            if isinstance(metric, dict):
                metric_name = metric.get("name", "") or metric.get("index_name", "unknown")
                dimensions_str = metric.get("dimensions", "")
                if dimensions_str:
                    dimensions = [dim.strip() for dim in dimensions_str.split("、")]
                else:
                    dimensions = ["组织", "期间", "区域", "事业部", "产品", "渠道"]
                available_dimensions[metric_name] = dimensions
    else:
        available_dimensions["default"] = ["组织", "期间", "区域", "事业部", "产品", "渠道"]

    return Command(update={"available_dimensions": available_dimensions})


def query_dimension_members(state, services: Optional[GraphServices] = None):
    """维度成员范围查询节点。"""
    available_dimensions_dict = state.get("available_dimensions", {})
    analysis_params = state.get("analysis_params", [])

    statistics_dimensions = []
    if analysis_params and isinstance(analysis_params, list):
        for param in analysis_params:
            if isinstance(param, dict) and "statistics_dimension" in param:
                stats_dims = param.get("statistics_dimension", [])
                if isinstance(stats_dims, list):
                    statistics_dimensions.extend(stats_dims)
    statistics_dimensions = list(set(statistics_dimensions))

    metric_dimension_members = {}
    if isinstance(available_dimensions_dict, dict):
        data_service = services.data_service if services else None
        if data_service is None:
            from services.data_service import get_data_service  # 延迟导入避免循环依赖

            data_service = get_data_service()
        for metric_name, dimensions_list in available_dimensions_dict.items():
            if isinstance(dimensions_list, list):
                filtered_dimensions = [
                    dim for dim in dimensions_list if dim not in statistics_dimensions
                ]
                dimension_values = data_service.get_dimension_members(metric_name, filtered_dimensions)
                metric_dimension_members[metric_name] = dimension_values

    return Command(update={"dimension_members": metric_dimension_members})


def query_metric_data(state, services: Optional[GraphServices] = None):
    """指标数据查询节点。"""
    extracted_dimension_values = state.get("extracted_dimension_values", [])
    data_service = services.data_service if services else None
    if data_service is None:
        from services.data_service import get_data_service  # 延迟导入避免循环依赖

        data_service = get_data_service()
    metric_data = data_service.query_metric_data(extracted_dimension_values)
    return Command(update={"metric_data": metric_data})

