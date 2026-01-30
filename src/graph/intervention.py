"""
统一的人工干预协议与应用逻辑。

目标：
- 指标选择（metric_choice）与维度修正（dimension_value_fix）共用一套前后端协议；
- 触发节点只需要构造 `intervention` 并跳转到 `human_intervention`；
- `human_intervention` 统一校验/应用 `intervention_data`，然后跳转回 `resume_node`。
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from graph.state import InterventionItem, InterventionRequest


def _require_choice(intervention: InterventionRequest, intervention_data: Dict[str, Any]) -> None:
    items = list(intervention.get("items") or [])
    missing: List[str] = []
    for it in items:
        key = str(it.get("key", "")).strip()
        if not key:
            continue
        value = intervention_data.get(key)
        if value is None or str(value).strip() == "":
            missing.append(key)
    if missing:
        raise ValueError(f"人工干预缺少必选项：{missing}")


def build_metric_choice_intervention(
    *,
    items: List[InterventionItem],
    resume_node: str,
    title: str = "人工干预：请选择指标",
    message: str = "相似度未达到阈值，请从候选指标中选择正确的指标编码。",
) -> InterventionRequest:
    return {
        "kind": "metric_choice",
        "title": title,
        "message": message,
        "items": items,
        "resume_node": resume_node,
    }


def build_dimension_value_fix_intervention(
    *,
    items: List[InterventionItem],
    resume_node: str,
    title: str = "人工干预：修正维度值",
    message: str = "检测到无效的维度值，请选择有效选项后继续。",
) -> InterventionRequest:
    return {
        "kind": "dimension_value_fix",
        "title": title,
        "message": message,
        "items": items,
        "resume_node": resume_node,
    }


def apply_metric_choice(
    *,
    state: Dict[str, Any],
    intervention: InterventionRequest,
    intervention_data: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    _require_choice(intervention, intervention_data)

    matched_metrics = list(state.get("matched_metrics") or [])
    user_choices: Dict[str, Any] = {}

    for it in list(intervention.get("items") or []):
        key = str(it.get("key", "")).strip()
        slot = int(it.get("slot", 0) or 0)
        selected_code = str(intervention_data.get(key, "")).strip()
        user_choices[key] = selected_code

        options = list(it.get("options") or [])
        chosen = None
        for opt in options:
            if str(opt.get("value", "")).strip() == selected_code:
                chosen = opt
                break
        if chosen is None:
            raise ValueError(f"选择的指标编码不在候选中：key={key}, value={selected_code}")

        metric = chosen.get("metric")
        if not isinstance(metric, dict):
            raise ValueError(f"候选指标缺少 metric payload：key={key}, value={selected_code}")

        # 确保下游能读取到字段（query_dimension_range 兼容 name/index_name）
        metric.setdefault("index_code", selected_code)
        metric.setdefault("index_name", metric.get("name") or metric.get("index_name") or "")

        while len(matched_metrics) <= slot:
            matched_metrics.append({})
        matched_metrics[slot] = metric

    updates = {
        "matched_metrics": matched_metrics,
        "intervention": None,
    }
    return updates, {"user_choices": user_choices}


def apply_dimension_value_fix(
    *,
    state: Dict[str, Any],
    intervention: InterventionRequest,
    intervention_data: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    _require_choice(intervention, intervention_data)

    extracted_dimension_values = list(state.get("extracted_dimension_values") or [])
    user_choices: Dict[str, Any] = {}

    for it in list(intervention.get("items") or []):
        key = str(it.get("key", "")).strip()
        index_name = str(it.get("index", "")).strip()
        dimension = str(it.get("dimension", "")).strip()
        selected_value = str(intervention_data.get(key, "")).strip()
        user_choices[key] = selected_value

        if not index_name or not dimension:
            raise ValueError(f"维度修正项缺少 index/dimension：key={key}")

        for extracted_item in extracted_dimension_values:
            if not isinstance(extracted_item, dict):
                continue
            if str(extracted_item.get("index", "")).strip() != index_name:
                continue
            parameters = extracted_item.get("parameter", [])
            if not isinstance(parameters, list):
                continue
            for param in parameters:
                if not isinstance(param, dict):
                    continue
                if dimension not in param:
                    continue
                if isinstance(param[dimension], list):
                    param[dimension] = [selected_value]
                else:
                    param[dimension] = selected_value

    updates = {
        "extracted_dimension_values": extracted_dimension_values,
        "invalid_dimension_items": [],
        "intervention": None,
    }
    return updates, {"user_choices": user_choices}


def apply_intervention(
    *,
    state: Dict[str, Any],
    intervention_data: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
    intervention = state.get("intervention") or {}
    if not isinstance(intervention, dict):
        raise ValueError("intervention 为空或格式错误，无法执行人工干预")

    kind = str(intervention.get("kind", "")).strip()
    resume_node = str(intervention.get("resume_node", "")).strip()
    if not resume_node:
        raise ValueError("intervention.resume_node 为空，无法继续执行")

    if kind == "metric_choice":
        updates, result = apply_metric_choice(
            state=state, intervention=intervention, intervention_data=intervention_data
        )
        return updates, result, resume_node

    if kind == "dimension_value_fix":
        updates, result = apply_dimension_value_fix(
            state=state, intervention=intervention, intervention_data=intervention_data
        )
        return updates, result, resume_node

    raise ValueError(f"不支持的 intervention.kind：{kind}")

