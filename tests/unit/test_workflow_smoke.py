"""
单元测试：使用 FakeLLM 跑通完整工作流（不依赖外部服务）。
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Iterable, List

import pytest

import importlib

from graph.builder import build_analysis_workflow
from graph.dependencies import GraphServices
from services.data_service import MockDataService


class _FakeLLM:
    """最小可用的 FakeLLM：支持 invoke + stream。"""

    def __init__(self, invoke_responses: List[str], stream_chunks: List[str]):
        self._invoke_responses = list(invoke_responses)
        self._stream_chunks = list(stream_chunks)

    def invoke(self, prompt: str):
        _ = prompt
        if not self._invoke_responses:
            raise RuntimeError("FakeLLM 没有更多 invoke 响应可用")
        return SimpleNamespace(content=self._invoke_responses.pop(0))

    def stream(self, prompt: str) -> Iterable[SimpleNamespace]:
        _ = prompt
        for chunk in self._stream_chunks:
            yield SimpleNamespace(content=chunk)


@pytest.mark.unit
def test_workflow_smoke_with_fake_services():
    # 按工作流顺序准备 invoke 响应：
    # 1) classify_intent
    # 2) extract_metrics
    # 3) extract_analysis_params
    # 4) extract_dimension_values
    # 5) generate_echarts
    fake_llm = _FakeLLM(
        invoke_responses=[
            json.dumps({"type": "management_diagnosis", "newQuestion": ""}, ensure_ascii=False),
            json.dumps({"index": ["销售收入"]}, ensure_ascii=False),
            "[]",
            json.dumps(
                [
                    {
                        "index": "销售收入",
                        "parameter": [
                            {
                                "组织": "环宇医疗",
                                "期间": ["2025年4月"],
                                "区域": "华东",
                                "产品": "超声",
                                "渠道": "国内直销",
                            }
                        ],
                    }
                ],
                ensure_ascii=False,
            ),
            "```json\n"
            + json.dumps(
                {"title": {"text": "示例图表"}, "xAxis": {"type": "category", "data": []}, "yAxis": {"type": "value"}, "series": []},
                ensure_ascii=False,
            )
            + "\n```",
        ],
        stream_chunks=["这是分析内容。"],
    )

    services = GraphServices(get_llm=lambda _: fake_llm, data_service=MockDataService())

    # 清理 builder 单例缓存，确保本次使用注入的 services
    builder = importlib.import_module("graph.builder")
    builder._cached_app = None
    app = build_analysis_workflow(services=services)

    result = app.invoke(
        {"user_question": "查询环宇医疗2025年4月华东区域超声产品各渠道销售收入", "prompt": "", "history": {}},
        config={"configurable": {"thread_id": "unit-test-thread"}},
    )

    assert isinstance(result, dict)
    assert result.get("type") == "management_diagnosis"
    assert result.get("metric_data") is not None
    assert result.get("analysis", {}).get("status") == "completed"
    assert isinstance(result.get("analysis", {}).get("analysis_result"), str)
    assert result.get("echarts", {}).get("status") == "completed"
    # 确保 echarts_json 是可解析 JSON
    json.loads(result.get("echarts", {}).get("echarts_json"))

