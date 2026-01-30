"""
只读：打印 RagFlow 中可见的 dataset/document 的名称与 ID。

用途：
- 你在 RagFlow UI 上手动创建了 dataset/document，但不知道它们的 id；
- 本脚本会通过 RagFlow API（只读查询）把 id 打印出来，方便你填到 conf.yaml 的 RAG_FLOW_DATASETS。

用法（仓库根目录）：
    python scripts/print_ragflow_ids.py

可选参数：
    --config <path>         指定配置文件路径（默认：./conf.yaml 或环境变量）
    --dataset-name <name>   只显示匹配名称的 dataset（包含匹配）
    --document-name <name>  只显示匹配名称的 document（包含匹配）
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Iterable, Optional

from utils import load_yaml_config


def _force_utf8_output() -> None:
    """在 Windows 下尽量避免中文输出乱码。"""
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _get_config_file_path(cli_path: Optional[str]) -> str:
    if cli_path:
        return str(Path(cli_path).expanduser().resolve())
    env_path = os.getenv("KINGDEEAI_CONFIG_PATH") or os.getenv("CONFIG_FILE_PATH")
    if env_path:
        return str(Path(env_path).expanduser().resolve())
    return str((Path.cwd() / "conf.yaml").resolve())


def _contains(haystack: str, needle: str) -> bool:
    return needle.strip().lower() in (haystack or "").strip().lower()


def _iter_datasets(rag: Any) -> Iterable[Any]:
    # ragflow_sdk 的 list_datasets() 通常返回 dataset 对象列表
    return rag.list_datasets() or []


def _iter_documents(dataset: Any) -> Iterable[Any]:
    # 根据 client.py 的用法：dataset.list_documents(id=..., page=..., page_size=...)
    # 这里不传 id，直接列出文档列表（若 SDK 不支持，会抛异常，我们上层捕获）
    return dataset.list_documents(page=1, page_size=200) or []


def main() -> int:
    _force_utf8_output()

    parser = argparse.ArgumentParser()
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dataset-name", dest="dataset_name", default="")
    parser.add_argument("--document-name", dest="document_name", default="")
    args = parser.parse_args()

    config_path = _get_config_file_path('D:\code\python\kingdeeai\conf.yaml')
    conf = load_yaml_config(config_path)
    rag_conf = conf.get("RAG_FLOW", {}) if isinstance(conf, dict) else {}
    if not isinstance(rag_conf, dict):
        rag_conf = {}
    base_url = str(rag_conf.get("base_url", "")).strip()
    api_key = str(rag_conf.get("api_key", "")).strip()

    if not base_url:
        raise SystemExit("RAG_FLOW.base_url 不能为空")
    if not api_key:
        raise SystemExit("RAG_FLOW.api_key 不能为空")

    from ragflow_sdk import RAGFlow  # type: ignore

    rag = RAGFlow(api_key=api_key, base_url=base_url)

    dataset_filter = str(args.dataset_name or "").strip()
    document_filter = str(args.document_name or "").strip()

    print(f"config: {config_path}")
    print("---- datasets / documents ----")

    any_printed = False
    for ds in _iter_datasets(rag):
        ds_id = str(getattr(ds, "id", "") or "")
        ds_name = str(getattr(ds, "name", "") or "")
        if dataset_filter and not _contains(ds_name, dataset_filter):
            continue

        any_printed = True
        print(f"\n[dataset] name={ds_name}  id={ds_id}")

        try:
            docs = list(_iter_documents(ds))
        except Exception as e:  # noqa: BLE001
            print(f"  (无法列出 documents：{e})")
            continue

        if not docs:
            print("  (无 documents)")
            continue

        for doc in docs:
            doc_id = str(getattr(doc, "id", "") or "")
            doc_name = str(getattr(doc, "name", "") or getattr(doc, "display_name", "") or "")
            if document_filter and not _contains(doc_name, document_filter):
                continue
            print(f"  [document] name={doc_name}  id={doc_id}")
            print("    conf.yaml 片段：")
            print("    - dataset_name: " + ds_name)
            print("      dataset_id: " + ds_id)
            print("      document_name: " + doc_name)
            print("      document_id: " + doc_id)

    if not any_printed:
        msg = "未找到任何可见 dataset"
        if dataset_filter:
            msg += f"（dataset-name 过滤：{dataset_filter}）"
        print(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

