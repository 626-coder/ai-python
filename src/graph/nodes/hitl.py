"""
人工干预（HITL）节点：deer-flow 风格

- 在节点内调用 interrupt(payload) 暂停
- 恢复时由 Command(resume=...) 把用户输入注入回来
"""

from __future__ import annotations

import time
from typing import Optional

from langgraph.types import Command, interrupt

from graph.dependencies import GraphServices
from graph.intervention import apply_intervention


def human_intervention(state, services: Optional[GraphServices] = None):
    """
    通用人工干预节点（公用）：
    - payload 只包含前端渲染所需的信息（chat_session_id + intervention）
    - 恢复时 resume 值应为 intervention_data dict
    """
    _ = services
    print("进入人工干预节点...")

    chat_session_id = state.get("chat_session_id", f"session_{int(time.time())}")
    intervention_payload = {
        "chat_session_id": chat_session_id,
        "intervention": state.get("intervention") or {},
    }

    intervention_data = interrupt(intervention_payload) or {}
    updates, apply_result, resume_node = apply_intervention(
        state=state, intervention_data=intervention_data
    )

    updated_state = {
        **updates,
        "status": "completed",
        "intervention_timestamp": time.time(),
        "intervention_result": {
            **apply_result,
            "chat_session_id": chat_session_id,
            "timestamp": time.time(),
        },
    }

    print("人工干预完成，工作流继续执行...")
    return Command(update=updated_state, goto=resume_node)

