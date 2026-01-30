"""
RagFlow 访问层（低层 SDK 封装）。

约束：
- 工作流节点不应直接 import 本包；
- 业务侧应通过 `DataService`（例如 `AnalysisDataService`）间接调用。
"""

from __future__ import annotations

from .client import RagflowClient, load_ragflow_settings, resolve_dataset_ids, _get_config_file_path

__all__ = [
    "RagflowClient",
    "load_ragflow_settings",
    "resolve_dataset_ids",
    "_get_config_file_path",
]

