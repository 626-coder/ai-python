# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
分析工作流构建器
"""

from __future__ import annotations

import time
import uuid

from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from graph.state import AnalysisState
from graph.dependencies import GraphServices, create_default_services
from graph.nodes.extraction import extract_analysis_params, extract_dimension_values, extract_metrics
from graph.nodes.generation import generate_analysis, generate_echarts
from graph.nodes.query import (
    query_dimension_members,
    query_dimension_range,
    query_metric_data,
    search_metrics_vector,
)
from graph.nodes.routing import classify_intent, handle_other_type
from graph.nodes.hitl import human_intervention
from graph.nodes.validation import validate_dimensions

_cached_app = None


def create_runnable_with_log(node_func, node_name: str):
    """为节点函数包装统一的状态记录与耗时统计。"""

    def runnable_func(state):
        # 约定：节点只返回“增量更新”，不要在 update 中回写整份 state（否则容易触发并发/重复写入错误）。
        # 因此这里需要负责把历史 node_status/trace_id 正确合并进本次更新里。
        current_node_status = dict(state.get("node_status", {}) or {})

        node_status = {
            "status": "running",
            "start_time": time.time(),
            "end_time": None,
            "error": None,
        }

        trace_id = state.get("trace_id") or str(uuid.uuid4())

        current_node_status[node_name] = node_status
        state_for_node = {**state, "node_status": current_node_status, "trace_id": trace_id}

        node_start_time = time.time()
        try:
            result = node_func(state_for_node)
            node_end_time = time.time()
            total_execution_time = node_end_time - node_start_time

            node_status.update(
                {
                    "status": "success",
                    "start_time": node_start_time,
                    "end_time": node_end_time,
                    "execution_time": total_execution_time,
                }
            )

            if isinstance(result, Command):
                cmd_update = result.update if isinstance(result.update, dict) else {}
                cmd_update.setdefault("trace_id", trace_id)
                merged_node_status = dict(current_node_status)
                merged_node_status.update(cmd_update.get("node_status", {}) or {})
                merged_node_status[node_name] = node_status
                cmd_update["node_status"] = merged_node_status
                result = Command(update=cmd_update, goto=result.goto, graph=result.graph)
            elif isinstance(result, dict):
                result.setdefault("trace_id", trace_id)
                merged_node_status = dict(current_node_status)
                merged_node_status.update(result.get("node_status", {}) or {})
                merged_node_status[node_name] = node_status
                result["node_status"] = merged_node_status
            else:
                result = {
                    "result": result,
                    "trace_id": trace_id,
                    "node_status": {node_name: node_status},
                }

            yield result

        except Exception as e:
            node_end_time = time.time()
            total_execution_time = node_end_time - node_start_time
            node_status.update(
                {
                    "status": "failure",
                    "start_time": node_start_time,
                    "end_time": node_end_time,
                    "execution_time": total_execution_time,
                    "error": str(e),
                }
            )
            error_state = {
                **state,
                "node_status": {**current_node_status, node_name: node_status},
                "error": str(e),
                "trace_id": trace_id,
            }
            yield error_state
            raise

    return RunnableLambda(runnable_func)


def build_analysis_workflow(services: GraphServices | None = None):
    """构建并编译分析工作流。

    参数:
        services: 可选的依赖集合（用于测试/替换实现）。为空则使用默认依赖。
    """
    global _cached_app
    if _cached_app is not None:
        return _cached_app

    services = services or create_default_services()

    workflow = StateGraph(AnalysisState)

    workflow.add_node(
        "classify_intent",
        create_runnable_with_log(lambda s: classify_intent(s, services), "classify_intent"),
    )
    workflow.add_node(
        "extract_metrics",
        create_runnable_with_log(lambda s: extract_metrics(s, services), "extract_metrics"),
    )
    workflow.add_node(
        "search_metrics_vector",
        create_runnable_with_log(lambda s: search_metrics_vector(s, services), "search_metrics_vector"),
    )
    workflow.add_node(
        "query_dimension_range",
        create_runnable_with_log(lambda s: query_dimension_range(s, services), "query_dimension_range"),
    )
    workflow.add_node(
        "extract_analysis_params",
        create_runnable_with_log(lambda s: extract_analysis_params(s, services), "extract_analysis_params"),
    )
    workflow.add_node(
        "query_dimension_members",
        create_runnable_with_log(lambda s: query_dimension_members(s, services), "query_dimension_members"),
    )
    workflow.add_node(
        "extract_dimension_values",
        create_runnable_with_log(lambda s: extract_dimension_values(s, services), "extract_dimension_values"),
    )
    workflow.add_node(
        "validate_dimensions",
        create_runnable_with_log(lambda s: validate_dimensions(s, services), "validate_dimensions"),
    )
    workflow.add_node(
        "human_intervention",
        create_runnable_with_log(lambda s: human_intervention(s, services), "human_intervention"),
    )
    workflow.add_node(
        "query_metric_data",
        create_runnable_with_log(lambda s: query_metric_data(s, services), "query_metric_data"),
    )
    workflow.add_node(
        "generate_analysis",
        create_runnable_with_log(lambda s: generate_analysis(s, services), "generate_analysis"),
    )
    workflow.add_node(
        "generate_echarts",
        create_runnable_with_log(lambda s: generate_echarts(s, services), "generate_echarts"),
    )
    workflow.add_node(
        "handle_other_type",
        create_runnable_with_log(lambda s: handle_other_type(s, services), "handle_other_type"),
    )

    workflow.add_edge(START, "classify_intent")

    def should_extract_metrics(state: AnalysisState) -> str:
        type_result = state.get("type", "")
        if type_result == "management_diagnosis":
            return "extract_metrics"
        return "handle_other_type"

    workflow.add_conditional_edges(
        "classify_intent",
        should_extract_metrics,
        {"extract_metrics": "extract_metrics", "handle_other_type": "handle_other_type"},
    )

    workflow.add_edge("extract_metrics", "search_metrics_vector")
    # 人工干预链路由节点自身 goto 决定
    workflow.add_edge("query_dimension_range", "extract_analysis_params")
    workflow.add_edge("extract_analysis_params", "query_dimension_members")
    workflow.add_edge("query_dimension_members", "extract_dimension_values")
    workflow.add_edge("extract_dimension_values", "validate_dimensions")
    # 人工干预链路由节点自身 goto 决定
    # human_intervention 节点会通过 Command.goto 跳转到 resume_node；
    # 这里不能再额外添加静态边，否则会出现同一步并发执行多个下游节点，触发重复写入错误。
    workflow.add_edge("query_metric_data", "generate_analysis")
    workflow.add_edge("generate_analysis", "generate_echarts")
    workflow.add_edge("generate_echarts", END)
    workflow.add_edge("handle_other_type", END)

    # deer-flow 风格：使用节点内 interrupt() 实现 HITL，不使用静态 breakpoints
    app = workflow.compile(checkpointer=MemorySaver())
    _cached_app = app
    return app

