"""
RagFlow 查询模块（只读）：检索 topK、列举 chunks。

注意：
- 该模块只负责“怎么查”，不负责任何业务解析或业务判断。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from ragflow.client import RagflowClient, _safe_get_attr


@dataclass(frozen=True)
class RetrievedChunk:
    """用于业务层的 chunk 视图（从 SDK Chunk 对象抽取必要字段）。"""

    id: str
    content: str
    similarity: float


def retrieve_top_k(
    client: RagflowClient,
    question: str,
    top_k: int = 3,
    similarity_threshold: float = 0.0,
) -> List[RetrievedChunk]:
    """
    用 RagFlow 的 `retrieve` 做检索，返回 top_k 个 chunk。

    说明：
    - `top_k` 通过 `page_size` 控制（RagFlow API 返回前 N 条）；\n
    - `similarity_threshold` 可以作为粗过滤（业务阈值仍建议在上层判断）。
    """
    dataset_id = str(_safe_get_attr(client.dataset, "id", ""))
    document_id = str(_safe_get_attr(client.document, "id", ""))
    if not dataset_id or not document_id:
        raise ValueError("dataset_id / document_id 为空，无法检索")

    chunks = client.rag.retrieve(
        question=question,
        dataset_ids=[dataset_id],
        document_ids=[document_id],
        page=1,
        page_size=max(1, int(top_k)),
        similarity_threshold=float(similarity_threshold),
        # 指标名称匹配：使用 RagFlow 默认的混合相似度（以向量为主）
        keyword=False,
        vector_similarity_weight=0.3,
    )

    results: List[RetrievedChunk] = []
    for c in chunks or []:
        cid = str(_safe_get_attr(c, "id", ""))
        content = str(_safe_get_attr(c, "content", ""))
        similarity = float(_safe_get_attr(c, "similarity", 0.0) or 0.0)
        results.append(RetrievedChunk(id=cid, content=content, similarity=similarity))

    results.sort(key=lambda x: x.similarity, reverse=True)
    return results[: max(1, int(top_k))]


def list_chunks(
    client: RagflowClient,
    keywords: Optional[str] = None,
    page: int = 1,
    page_size: int = 30,
) -> List[RetrievedChunk]:
    """列出当前 document 的 chunks（可选关键词过滤）。"""
    chunks = client.document.list_chunks(keywords=keywords, page=page, page_size=page_size)
    results: List[RetrievedChunk] = []
    for c in chunks or []:
        results.append(
            RetrievedChunk(
                id=str(_safe_get_attr(c, "id", "")),
                content=str(_safe_get_attr(c, "content", "")),
                similarity=float(_safe_get_attr(c, "similarity", 0.0) or 0.0),
            )
        )
    return results

