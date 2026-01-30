"""
指标元数据目录（业务层封装）。

职责：
- 负责将“假指标元数据”（来自 MockDataService）初始化到 RagFlow；
- 负责按“指标名称”检索 RagFlow 的 topK，并做阈值判断（0.95）；
- 该模块不应被工作流节点直接 import，应由 `AnalysisDataService` 统一对外提供。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from utils.config_loader import load_yaml_config
from ragflow.client import RagflowClient
from ragflow.query import retrieve_top_k


def _load_dataset_names(config_path: Optional[str]) -> Tuple[str, str]:
    """从配置中读取 dataset_name/document_name（不在 client.py 内读取）。"""
    conf = load_yaml_config(config_path) if config_path else load_yaml_config("conf.yaml")
    rag_conf = conf.get("RAG_FLOW", {}) if isinstance(conf, dict) else {}
    if not isinstance(rag_conf, dict):
        rag_conf = {}

    dataset_name = str(rag_conf.get("dataset_name", "")).strip()
    document_name = str(rag_conf.get("document_name", "")).strip()
    if dataset_name and document_name:
        return dataset_name, document_name

    # 若未在 RAG_FLOW 下指定名称，则默认取注册表的第一条（测试/本地开发可用）
    registry = conf.get("RAG_FLOW_DATASETS", []) if isinstance(conf, dict) else []
    if isinstance(registry, list) and registry:
        first = registry[0] if isinstance(registry[0], dict) else {}
        ds = str(first.get("dataset_name", "")).strip()
        doc = str(first.get("document_name", "")).strip()
        if ds and doc:
            return ds, doc

    # 最后兜底：保持一个默认名称（但仍需要 registry 中存在对应记录才能运行）
    return "kingdeeai_指标元数据", "指标元数据.jsonl"


@dataclass(frozen=True)
class MetricMatchResult:
    """指标匹配结果（用于业务层/服务层）。"""

    selected: Optional[Dict[str, Any]]
    candidates: List[Dict[str, Any]]
    needs_human_intervention: bool


class MetricCatalog:
    """指标元数据目录（RagFlow-backed）。"""

    def __init__(
        self,
        client: RagflowClient,
        threshold: float = 0.95,
        top_k: int = 3,
    ) -> None:
        self._client = client
        self._threshold = float(threshold)
        self._top_k = int(top_k)

    @classmethod
    def from_conf(
        cls,
        dataset_name: Optional[str] = None,
        document_name: Optional[str] = None,
        config_path: Optional[str] = None,
        threshold: float = 0.45,
        top_k: int = 3,
    ) -> "MetricCatalog":
        if not dataset_name or not document_name:
            dataset_name, document_name = _load_dataset_names(config_path)
        client = RagflowClient.from_conf(
            dataset_name=dataset_name, document_name=document_name, config_path=config_path
        )
        return cls(client=client, threshold=threshold, top_k=top_k)

    def _parse_metric(self, content: str) -> Optional[Dict[str, Any]]:
        if not content:
            return None

        # 1) 兼容旧格式：content 可能是 JSON 或包含 JSON
        try:
            obj = json.loads(content)
            if isinstance(obj, dict):
                return {
                    "index_code": str(obj.get("index_code", "")).strip(),
                    "index_name": str(obj.get("index_name", "")).strip(),
                }
        except Exception:
            pass

        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            try:
                obj = json.loads(content[start : end + 1])
                if isinstance(obj, dict):
                    return {
                        "index_code": str(obj.get("index_code", "")).strip(),
                        "index_name": str(obj.get("index_name", "")).strip(),
                    }
            except Exception:
                pass

        # 2) 当前格式：只存可读文本（指标名称/指标编码）
        index_name = ""
        index_code = ""
        for raw in content.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("指标名称："):
                index_name = line.split("：", 1)[1].strip()
            elif line.startswith("指标编码："):
                index_code = line.split("：", 1)[1].strip()
        if index_code or index_name:
            return {"index_code": index_code, "index_name": index_name}
        return None

    def match_metric(self, query_metric_name: str) -> MetricMatchResult:
        """
        按指标名称检索 RagFlow 的 topK。

        返回：
        - candidates：最多 topK 条
        - selected：若最高相似度 >= threshold，则直接选中（否则为 None）
        - needs_human_intervention：若未达到阈值且候选不为空，则为 True（后续可接入人工选择）
        """
        # 使用 RagFlow 自带的相似度：直接调用 retrieve() 并读取 Chunk.similarity
        chunks = retrieve_top_k(self._client, question=query_metric_name, top_k=self._top_k)
        candidates: List[Dict[str, Any]] = []
        for c in chunks:
            obj = self._parse_metric(c.content) or {}
            index_code = str(obj.get("index_code", "")).strip()
            index_name = str(obj.get("index_name", "")).strip()
            if not index_code and not index_name:
                continue
            candidates.append(
                {
                    "index_code": index_code,
                    "index_name": index_name,
                    "similarity_score": float(c.similarity or 0.0),
                }
            )

        candidates.sort(key=lambda x: x.get("similarity_score", 0.0), reverse=True)
        candidates = candidates[: self._top_k]
        best = candidates[0] if candidates else None
        best_score = float(best.get("similarity_score", 0.0)) if best else 0.0
        selected = best if best and best_score >= self._threshold else None
        needs = bool(candidates) and selected is None
        return MetricMatchResult(selected=selected, candidates=candidates, needs_human_intervention=needs)

    def as_data_service_results(self, query_metric_name: str) -> Tuple[List[Dict[str, Any]], bool]:
        """
        将检索结果转换为 `DataService.search_metrics` 的返回结构，并同时返回是否需要人工干预。
        """
        result = self.match_metric(query_metric_name)
        # DataService 统一使用 index_name/index_code 字段名
        normalized = []
        for c in result.candidates:
            normalized.append(
                {
                    "index_name": c.get("index_name", ""),
                    "index_code": c.get("index_code", ""),
                    "similarity_score": c.get("similarity_score", 0.0),
                }
            )
        return normalized, result.needs_human_intervention

