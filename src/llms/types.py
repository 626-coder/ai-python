"""
LLM 相关类型定义（只放类型/协议，不放实现）。
"""

from __future__ import annotations

from typing import Literal

# 可用的 LLM 类型
LLMType = Literal["basic", "reasoning", "vision", "code"]

