# 集成测试：RAGFlow 连接与指标入库/检索。

from __future__ import annotations

import os
from pathlib import Path

import pytest

from utils import load_yaml_config


def _get_config_file_path() -> str:
    env_path = os.getenv("KINGDEEAI_CONFIG_PATH") or os.getenv("CONFIG_FILE_PATH")
    if env_path:
        return str(Path(env_path).expanduser().resolve())
    cwd_candidate = Path.cwd() / "conf.yaml"
    return str(cwd_candidate.resolve())


@pytest.mark.integration
@pytest.mark.slow
def test_ragflow_connection():
    from ragflow_sdk import RAGFlow

    conf = load_yaml_config(_get_config_file_path())
    ragflow_conf = conf.get("RAG_FLOW", {})
    base_url = ragflow_conf.get("base_url", "")
    api_key = ragflow_conf.get("api_key", "")

    assert base_url, "RAG_FLOW.base_url 不能为空"
    assert api_key, "RAG_FLOW.api_key 不能为空"

    rag = RAGFlow(api_key=api_key, base_url=base_url)
    datasets = rag.list_datasets()
    print("datasets:", datasets)
    assert datasets is not None


@pytest.mark.integration
@pytest.mark.slow
def test_metric_catalog_retrieve_only():
    # 仅验证查询（不做任何写入/初始化）。知识库内容由 RagFlow UI 手动维护。
    from services.metric_catalog import MetricCatalog
    from ragflow import load_ragflow_settings, resolve_dataset_ids

    conf = load_yaml_config(_get_config_file_path())
    rag_conf = conf.get("RAG_FLOW", {}) if isinstance(conf, dict) else {}
    if not isinstance(rag_conf, dict):
        rag_conf = {}
    dataset_name = str(rag_conf.get("dataset_name", "")).strip()
    document_name = str(rag_conf.get("document_name", "")).strip()
    if not dataset_name or not document_name:
        # 未指定时，默认使用注册表第一条（测试选其中一个即可）
        registry = conf.get("RAG_FLOW_DATASETS", []) if isinstance(conf, dict) else []
        if isinstance(registry, list) and registry and isinstance(registry[0], dict):
            dataset_name = dataset_name or str(registry[0].get("dataset_name", "")).strip()
            document_name = document_name or str(registry[0].get("document_name", "")).strip()
    dataset_name = dataset_name or "kingdeeai_指标元数据"
    document_name = document_name or "指标元数据.jsonl"
    settings = load_ragflow_settings(_get_config_file_path())
    dataset_id, document_id = resolve_dataset_ids(
        settings.registry, dataset_name=dataset_name, document_name=document_name
    )
    assert dataset_id, "请在 conf.yaml 配置 RAG_FLOW_DATASETS（不允许遍历兜底）"
    assert document_id, "请在 conf.yaml 配置 RAG_FLOW_DATASETS（不允许遍历兜底）"

    catalog = MetricCatalog.from_conf(
        dataset_name=dataset_name,
        document_name=document_name,
        config_path=_get_config_file_path(),
        threshold=0.45,
        top_k=3,
    )
    result = catalog.match_metric("销售收入")
    # 允许为空：因为知识库由 UI 手动维护，测试只要求“查询链路不报错”
    assert isinstance(result.candidates, list)

