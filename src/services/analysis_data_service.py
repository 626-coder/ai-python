"""
分析业务 DataService（对外提供工作流需要的数据能力）。

说明：
- 该类代表“分析场景的业务数据服务封装”，而不是某个特定技术实现；
- 当前仅 `search_metrics()` 使用 RagFlow 指标目录，其它方法委托 fallback（默认 Mock）。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from services.data_service import DataService, MockDataService
from services.metric_catalog import MetricCatalog


class AnalysisDataService(DataService):
    """分析业务的 DataService（指标元数据检索由 MetricCatalog 提供）。"""

    def __init__(
        self,
        metric_catalog: MetricCatalog,
        fallback: Optional[DataService] = None,
    ) -> None:
        self._metric_catalog = metric_catalog
        self._fallback = fallback or MockDataService()

    @classmethod
    def from_conf(
        cls,
        dataset_name: Optional[str] = None,
        document_name: Optional[str] = None,
        config_path: Optional[str] = None,
        threshold: float = 0.45,
        top_k: int = 3,
        fallback: Optional[DataService] = None,
    ) -> "AnalysisDataService":
        catalog = MetricCatalog.from_conf(
            dataset_name=dataset_name,
            document_name=document_name,
            config_path=config_path,
            threshold=threshold,
            top_k=top_k,
        )
        return cls(metric_catalog=catalog, fallback=fallback)

    def search_metrics(self, indices: List[str]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for q in indices or []:
            q = str(q).strip()
            if not q:
                continue
            try:
                candidates, needs = self._metric_catalog.as_data_service_results(q)
                for c in candidates:
                    c["needs_human_intervention"] = needs
                    # 维度信息从“DB（当前 mock）”查询，不从 RagFlow 取
                    index_code = str(c.get("index_code", "")).strip()
                    c["dimensions"] = self._get_dimensions_by_code(index_code)
                results.extend(candidates)
            except Exception:
                results.extend(self._fallback.search_metrics([q]))
        return results

    def _get_dimensions_by_code(self, index_code: str) -> str:
        """从 mock DB（当前使用 MockDataService）查询维度。"""
        if not index_code:
            return ""
        getter = getattr(self._fallback, "get_metric_dimensions_by_code", None)
        if callable(getter):
            return getter(index_code) or ""
        return ""

    def get_dimension_members(self, metric_name: str, dimensions: List[str]) -> Dict[str, List[str]]:
        return self._fallback.get_dimension_members(metric_name, dimensions)

    def query_metric_data(self, extracted_dimension_values: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        return self._fallback.query_metric_data(extracted_dimension_values)

    def validate_dimension_value(self, index_name: str, dimension: str, value: Any) -> bool:
        return self._fallback.validate_dimension_value(index_name, dimension, value)

    def get_valid_dimension_options(self, index_name: str, dimension: str) -> List[Any]:
        return self._fallback.get_valid_dimension_options(index_name, dimension)

