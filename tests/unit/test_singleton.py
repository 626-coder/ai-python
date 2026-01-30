"""
单元测试：工作流构建单例行为。
"""

from __future__ import annotations

import importlib

import pytest


@pytest.mark.unit
def test_build_workflow_is_cached_singleton():
    # 为了保证测试独立性，这里显式重载 builder 模块
    builder = importlib.import_module("graph.builder")
    builder._cached_app = None

    app1 = builder.build_analysis_workflow()
    app2 = builder.build_analysis_workflow()

    assert app1 is app2

