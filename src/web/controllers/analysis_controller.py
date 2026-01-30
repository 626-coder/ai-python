"""
分析相关接口控制器（类似 Java 的 AnalysisController）。

原则：
- 这里只放路由与请求编排（控制器层），不做 FastAPI app 的创建/启动；
- 通过 request.app.state 访问 app 级依赖（例如 templates）。
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, AsyncGenerator, Dict, Optional

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

from graph import build_analysis_workflow
from langgraph.types import Command

router = APIRouter()


NODE_NAME_MAP = {
    "classify_intent": "意图分类",
    "extract_metrics": "指标提取",
    "search_metrics_vector": "指标检索",
    "query_dimension_range": "维度范围查询",
    "extract_analysis_params": "分析参数提取",
    "query_dimension_members": "维度成员查询",
    "extract_dimension_values": "维度值提取",
    "validate_dimensions": "维度验证",
    "human_intervention": "人工干预",
    "query_metric_data": "指标数据查询",
    "generate_analysis": "分析生成",
    "generate_echarts": "图表生成",
    "handle_other_type": "其他类型处理",
}


def _sse_data(payload: Dict[str, Any]) -> str:
    return f"data: {json.dumps(payload)}\n\n"


async def _emit_stream_token(token: str) -> AsyncGenerator[str, None]:
    yield _sse_data({"type": "stream", "token": token})
    await asyncio.sleep(0.1)


def _safe_get_checkpoint_state(workflow_app, config: Dict[str, Any]) -> Dict[str, Any]:
    try:
        values = workflow_app.get_state(config).values
        return values if isinstance(values, dict) else {}
    except Exception:
        return {}


def _build_intervention_request(
    *,
    payload: Dict[str, Any],
    full_state: Dict[str, Any],
    config: Dict[str, Any],
) -> Dict[str, Any]:
    thread_id = (config.get("configurable") or {}).get("thread_id")
    return {
        "type": "intervention_request",
        "needs_intervention": True,
        "chat_session_id": payload.get("chat_session_id") or full_state.get("chat_session_id") or thread_id,
        "intervention": payload.get("intervention", {}) or full_state.get("intervention", {}),
        "state": full_state,
    }


async def _handle_custom_event(event_data: Any) -> AsyncGenerator[str, None]:
    if not isinstance(event_data, dict):
        return

    # 兼容两种写法：{"stream": "..."} 或多个 key 里包含 stream
    if "stream" in event_data:
        token = event_data.get("stream")
        if token:
            async for msg in _emit_stream_token(str(token)):
                yield msg
        return

    for key, value in event_data.items():
        if key == "stream" and value:
            async for msg in _emit_stream_token(str(value)):
                yield msg


async def _handle_messages_event(event_data: Any) -> AsyncGenerator[str, None]:
    if not (isinstance(event_data, tuple) and len(event_data) >= 2):
        return

    aimessage_chunk = event_data[0]
    metadata = event_data[1]
    node_name = metadata.get("langgraph_node", "")
    if node_name != "generate_analysis":
        return

    token = getattr(aimessage_chunk, "content", None)
    if token:
        async for msg in _emit_stream_token(str(token)):
            yield msg


async def _handle_updates_event(
    *,
    workflow_app,
    event_data: Dict[str, Any],
    config: Dict[str, Any],
    sent_node_completions: set,
) -> AsyncGenerator[str, None]:
    # deer-flow 风格：interrupt() 触发时，会在 updates 顶层出现 "__interrupt__"
    if "__interrupt__" in event_data:
        try:
            interrupt_item = (event_data.get("__interrupt__") or [None])[0]
            payload = getattr(interrupt_item, "value", None) or {}
        except Exception:
            payload = {}

        full_state = _safe_get_checkpoint_state(workflow_app, config)
        yield _sse_data(
            _build_intervention_request(payload=payload, full_state=full_state, config=config)
        )
        await asyncio.sleep(0.1)
        return

    for node_name, node_output in event_data.items():
        if not isinstance(node_output, dict):
            continue

        node_status_dict = node_output.get("node_status", {})
        node_specific_status = node_status_dict.get(node_name, {})

        if isinstance(node_specific_status, dict) and node_specific_status.get("status") == "success":
            if node_name in sent_node_completions:
                continue

            friendly_name = NODE_NAME_MAP.get(node_name, node_name)
            if node_name == "generate_echarts":
                echarts_info = node_output.get("echarts", {})
                if (
                    echarts_info.get("status") == "completed"
                    and echarts_info.get("echarts_json") != "{}"
                ):
                    yield _sse_data({"type": "echarts", "echarts_json": echarts_info["echarts_json"]})
                    await asyncio.sleep(0.1)
                    sent_node_completions.add(node_name)
                    continue

            yield _sse_data(
                {
                    "type": "stream",
                    "token": f"节点 {friendly_name} 完成，执行时间: {node_specific_status.get('execution_time', 0):.4f}秒\n",
                    "node_name": node_name,
                    "node_info": node_specific_status,
                }
            )
            await asyncio.sleep(0.1)
            sent_node_completions.add(node_name)

async def stream_workflow_chunks(input_state: Any, config: Dict[str, Any]) -> AsyncGenerator[str, None]:
    """
    通用工作流流式执行器：把 workflow_app.stream() 的输出转换为 SSE 格式。
    """
    sent_node_completions = set()
    workflow_app = build_analysis_workflow()

    for chunk in workflow_app.stream(
        input_state,
        config=config,
        stream_mode=["updates", "messages"],
        debug=True,
    ):
        if not isinstance(chunk, tuple) or len(chunk) != 2:
            continue

        event_type, event_data = chunk

        if event_type == "custom":
            async for msg in _handle_custom_event(event_data):
                yield msg

        elif event_type == "messages":
            async for msg in _handle_messages_event(event_data):
                yield msg

        elif event_type == "updates" and isinstance(event_data, dict):
            async for msg in _handle_updates_event(
                workflow_app=workflow_app,
                event_data=event_data,
                config=config,
                sent_node_completions=sent_node_completions,
            ):
                yield msg

    yield _sse_data({"type": "done", "done": True})


class QueryRequest(BaseModel):
    user_question: str
    history: Optional[Dict] = None


class ChatRequest(BaseModel):
    # 首次提问（query）
    user_question: Optional[str] = None
    history: Optional[Dict] = None

    # 人工干预恢复（intervene）
    chat_session_id: Optional[str] = None
    intervention_data: Optional[Dict] = None


@router.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    templates = getattr(request.app.state, "templates", None)
    if templates is None:
        raise RuntimeError("templates 未初始化：请在 app.py 中设置 app.state.templates")
    return templates.TemplateResponse("index.html", {"request": request})


@router.post("/api/chat")
async def process_chat(request: ChatRequest):
    """
    单入口接口：
    - 首次提问：传 user_question（可带 history）
    - 人工干预恢复：传 chat_session_id + intervention_data
    """

    async def event_generator():
        # query 分支
        if request.user_question:
            chat_session_id = (
                request.chat_session_id
                or f"session_{int(time.time())}_{hash(str(request.user_question)) % 10000}"
            )
            initial_state = {
                "user_question": request.user_question,
                "prompt": "",
                "history": request.history or {},
                "node_status": {},
                "chat_session_id": chat_session_id,
            }
            config = {"configurable": {"thread_id": chat_session_id}}
            async for sse_msg in stream_workflow_chunks(initial_state, config):
                yield sse_msg
            return

        # intervene 分支
        if request.chat_session_id and request.intervention_data is not None:
            chat_session_id = request.chat_session_id
            config = {"configurable": {"thread_id": chat_session_id}}
            try:
                workflow_app = build_analysis_workflow()
                workflow_app.get_state(config).values
            except Exception as e:
                print(f"[错误] 获取 checkpoint 失败: {e}")
                yield f"data: {json.dumps({'type': 'error', 'message': '会话不存在或已过期'})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'done': True})}\n\n"
                return

            yield f"data: {json.dumps({'type': 'intervention_complete', 'message': '人工干预已完成，继续执行工作流...'})}\n\n"
            await asyncio.sleep(0.1)
            async for sse_msg in stream_workflow_chunks(Command(resume=request.intervention_data), config):
                yield sse_msg
            return

        # 参数非法
        yield f"data: {json.dumps({'type': 'error', 'message': '请求参数不完整：需要 user_question 或 chat_session_id + intervention_data'})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'done': True})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

