# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
校验/人工干预阶段节点。
"""

from __future__ import annotations

from typing import Optional

from langgraph.types import Command

from graph.dependencies import GraphServices
from graph.intervention import build_dimension_value_fix_intervention


def validate_dimensions(state, services: Optional[GraphServices] = None):
    """维度校验节点。"""
    extracted_dimension_values = state.get("extracted_dimension_values", [])

    validated_dimensions = {}
    invalid_items = []
    processed_index_dimension = set()

    if extracted_dimension_values and isinstance(extracted_dimension_values, list):
        data_service = services.data_service if services else None
        if data_service is None:
            from services.data_service import get_data_service  # 延迟导入避免循环依赖

            data_service = get_data_service()

        for item in extracted_dimension_values:
            if not isinstance(item, dict):
                continue
            index_name = item.get("index", "")
            if not index_name:
                continue

            parameters = item.get("parameter", [])
            if not parameters or not isinstance(parameters, list):
                continue

            for param in parameters:
                if not isinstance(param, dict):
                    continue
                for dimension, values in param.items():
                    index_dimension_key = f"{index_name}_{dimension}"
                    if index_dimension_key in processed_index_dimension:
                        continue

                    if isinstance(values, list):
                        invalid_values = [
                            value
                            for value in values
                            if not data_service.validate_dimension_value(index_name, dimension, value)
                        ]
                        if invalid_values:
                            validated_dimensions[index_dimension_key] = False
                            invalid_items.append(
                                {
                                    "index": index_name,
                                    "dimension": dimension,
                                    "invalid_values": invalid_values,
                                    "valid_options": data_service.get_valid_dimension_options(index_name, dimension),
                                }
                            )
                            processed_index_dimension.add(index_dimension_key)
                    else:
                        if not data_service.validate_dimension_value(index_name, dimension, values):
                            validated_dimensions[index_dimension_key] = False
                            invalid_items.append(
                                {
                                    "index": index_name,
                                    "dimension": dimension,
                                    "invalid_values": [values],
                                    "valid_options": data_service.get_valid_dimension_options(index_name, dimension),
                                }
                            )
                            processed_index_dimension.add(index_dimension_key)

    if invalid_items:
        items = []
        for i, it in enumerate(invalid_items):
            if not isinstance(it, dict):
                continue
            index_name = str(it.get("index", "")).strip()
            dimension = str(it.get("dimension", "")).strip()
            invalid_values = list(it.get("invalid_values") or [])
            valid_options = list(it.get("valid_options") or [])

            key = f"dim_fix_{i}"
            label = f"指标：{index_name}；维度：{dimension}；无效值：{('、'.join(invalid_values) if invalid_values else '')}"
            options = [{"value": str(v), "label": str(v)} for v in valid_options]

            items.append(
                {
                    "key": key,
                    "label": label,
                    "options": options,
                    "index": index_name,
                    "dimension": dimension,
                    "invalid_values": invalid_values,
                }
            )

        intervention_updates = {
            "validated_dimensions": validated_dimensions,
            "invalid_dimension_items": invalid_items,
            "intervention": build_dimension_value_fix_intervention(
                items=items, resume_node="query_metric_data"
            ),
        }
        print("检测到无效的维度值，需要人工干预...")
        return Command(update=intervention_updates, goto="human_intervention")

    final_updates = {
        "validated_dimensions": validated_dimensions,
        "extracted_dimension_values": extracted_dimension_values,
        "intervention": None,
        "invalid_dimension_items": [],
    }
    print(f"维度校验完成，结果: {validated_dimensions}")
    return Command(update=final_updates, goto="query_metric_data")
