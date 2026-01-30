"""
RagFlow 客户端封装：读取配置、初始化 SDK、确保 dataset/document 存在。

说明：
- 这里的目标是提供一个“可复用的连接与定位”能力，供 query/write/delete 等模块使用；
- 不在这里实现业务规则（例如 0.95 阈值判定），业务规则放在更高层（如 metric_catalog）。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from utils.config_loader import load_yaml_config

if TYPE_CHECKING:  # pragma: no cover
    from ragflow_sdk import RAGFlow


def _get_config_file_path() -> str:
    """获取配置文件路径（优先环境变量，其次工作目录，最后仓库根目录兜底）。"""
    env_path = os.getenv("KINGDEEAI_CONFIG_PATH") or os.getenv("CONFIG_FILE_PATH")
    if env_path:
        return str(Path(env_path).expanduser().resolve())

    cwd_candidate = Path.cwd() / "conf.yaml"
    if cwd_candidate.exists():
        return str(cwd_candidate.resolve())

    # 兜底：在仓库内直接运行时，尝试从源码目录推断
    fallback = Path(__file__).resolve().parents[3] / "conf.yaml" 
    return str(fallback)


@dataclass(frozen=True)
class RagflowSettings:
    """RagFlow 连接配置。"""

    base_url: str
    api_key: str
    # 数据集注册表（从 conf.yaml 读入，后续可替换为 DB 查询）
    registry: List[Dict[str, Any]]


def load_ragflow_settings(config_path: Optional[str] = None) -> RagflowSettings:
    """从 `conf.yaml` 读取 RagFlow 配置。"""
    path = config_path or _get_config_file_path()
    conf = load_yaml_config(path)
    rag_conf = conf.get("RAG_FLOW", {}) if isinstance(conf, dict) else {}
    if not isinstance(rag_conf, dict):
        rag_conf = {}

    base_url = str(rag_conf.get("base_url", "")).strip()
    api_key = str(rag_conf.get("api_key", "")).strip()

    registry = conf.get("RAG_FLOW_DATASETS", []) if isinstance(conf, dict) else []
    if not isinstance(registry, list):
        registry = []

    return RagflowSettings(
        base_url=base_url,
        api_key=api_key,
        registry=registry,
    )


def _safe_get_attr(obj: Any, name: str, default: Any = "") -> Any:
    """安全读取 SDK 对象属性（兼容不同版本字段命名差异）。"""
    return getattr(obj, name, default)


def resolve_dataset_ids(registry: Any, dataset_name: str, document_name: str) -> Tuple[str, str]:
    """从 RAG_FLOW_DATASETS 列表中解析 dataset_id / document_id。"""
    if not isinstance(registry, list):
        return "", ""
    for item in registry:
        if not isinstance(item, dict):
            continue
        name = str(item.get("dataset_name", "")).strip()
        doc_name = str(item.get("document_name", "")).strip()
        if name == dataset_name and (not doc_name or doc_name == document_name):
            ds_id = str(item.get("dataset_id", "")).strip()
            doc_id = str(item.get("document_id", "")).strip()
            if ds_id and doc_id:
                return ds_id, doc_id
    return "", ""


@dataclass
class RagflowClient:
    """RagFlow 客户端：持有 rag sdk 以及定位到的 dataset/document。"""

    rag: RAGFlow
    dataset: Any
    document: Any

    @classmethod
    def create(
        cls, settings: RagflowSettings, dataset_id: str, document_id: str
    ) -> "RagflowClient":
        """创建 RagflowClient（严格模式：必须提供 dataset_id/document_id）。"""
        if not settings.base_url:
            raise ValueError("RAG_FLOW.base_url 不能为空")
        if not settings.api_key:
            raise ValueError("RAG_FLOW.api_key 不能为空")
        if not dataset_id or not document_id:
            raise ValueError(
                "未能从 RAG_FLOW_DATASETS 解析到 dataset_id / document_id。"
                "请先在 RagFlow UI 手动创建 dataset/document 并把 id 写入 conf.yaml 的 RAG_FLOW_DATASETS。"
            )

        # 延迟导入：避免在未使用 RagFlow 时引入硬依赖
        from ragflow_sdk import RAGFlow  # type: ignore

        rag = RAGFlow(api_key=settings.api_key, base_url=settings.base_url)
        dataset = get_dataset_by_id(rag, dataset_id=dataset_id)
        document = get_document_by_id(dataset, document_id=document_id)
        return cls(rag=rag, dataset=dataset, document=document)

    @classmethod
    def from_conf(
        cls, dataset_name: str, document_name: str, config_path: Optional[str] = None
    ) -> "RagflowClient":
        """从配置文件创建 RagflowClient。"""
        settings = load_ragflow_settings(config_path=config_path)
        dataset_id, document_id = resolve_dataset_ids(
            settings.registry, dataset_name=dataset_name, document_name=document_name
        )
        if not dataset_id or not document_id:
            raise ValueError(
                f"未在 RAG_FLOW_DATASETS 中找到名称为 '{dataset_name}' 的 dataset/document 记录。"
                "请先在 RagFlow UI 手动创建 dataset/document 并把 id 写入 conf.yaml 的 RAG_FLOW_DATASETS。"
            )
        return cls.create(settings, dataset_id=dataset_id, document_id=document_id)

    def ids(self) -> Tuple[str, str]:
        """返回 (dataset_id, document_id)。"""
        return str(_safe_get_attr(self.dataset, "id", "")), str(_safe_get_attr(self.document, "id", ""))


def get_dataset_by_id(rag: Any, dataset_id: str):
    """按 dataset_id 精确获取 dataset"""
    if not dataset_id:
        raise ValueError("dataset_id 不能为空")
    datasets = rag.list_datasets(id=dataset_id)
    if not datasets:
        raise RuntimeError(f"未找到 dataset_id={dataset_id} 对应的数据集（请检查 conf.yaml 是否填写正确）")
    return datasets[0]


def get_document_by_id(dataset: Any, document_id: str):
    """按 document_id 精确获取 document"""
    if not document_id:
        raise ValueError("document_id 不能为空")
    docs = dataset.list_documents(id=document_id, page=1, page_size=1)
    if not docs:
        raise RuntimeError(
            f"未找到 document_id={document_id} 对应的文档（请检查 conf.yaml 是否填写正确）"
        )
    return docs[0]


def to_dict(obj: Any) -> Dict[str, Any]:
    """将 SDK 对象转为 dict（尽量兼容）。"""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "model_dump"):
        return obj.model_dump()  # pydantic v2
    if hasattr(obj, "dict"):
        return obj.dict()  # pydantic v1
    if hasattr(obj, "__dict__"):
        return dict(obj.__dict__)
    return {"value": str(obj)}

