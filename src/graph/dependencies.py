"""
工作流依赖注入（DI）载体（Graph 依赖集合）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from langchain_core.language_models import BaseChatModel

from llms.types import LLMType
from llms.llm import get_llm_by_type
from services.analysis_data_service import AnalysisDataService
from services.data_service import DataService, get_data_service


@dataclass(frozen=True)
class GraphServices:
    """工作流运行所需的依赖集合。"""

    get_llm: Callable[[LLMType], BaseChatModel]
    data_service: DataService


def create_default_services() -> GraphServices:
    """创建默认依赖（生产/本地运行）。"""
    fallback = get_data_service()
    try:
        data_service: DataService = AnalysisDataService.from_conf(fallback=fallback)
    except Exception:
        # RagFlow 未配置或服务不可用时，兜底为原有 DataService
        data_service = fallback
    return GraphServices(get_llm=get_llm_by_type, data_service=data_service)

