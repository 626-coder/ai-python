# 版权所有 (c) 2025 Bytedance Ltd. 及其关联方
# SPDX-License-Identifier: MIT

"""
LLM 工厂：根据配置创建并缓存不同用途的 LLM 实例。
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict

import httpx
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from utils.config_loader import load_yaml_config
from llms.types import LLMType
from llms.providers.dashscope import ChatDashscope

logger = logging.getLogger(__name__)

_llm_cache: dict[LLMType, BaseChatModel] = {}

ALLOWED_LLM_CONFIG_KEYS = {
    "model",
    "api_key",
    "base_url",
    "max_retries",
    "timeout",
    "max_tokens",
    "temperature",
    "top_p",
    "frequency_penalty",
    "presence_penalty",
    "stop",
    "n",
    "stream",
    "logprobs",
    "echo",
    "best_of",
    "logit_bias",
    "user",
    "seed",
    "verify_ssl",
    "extra_body",
}


def _get_config_file_path() -> str:
    """
    获取配置文件路径
    优先级：环境变量 -> 项目根目录(基于源码位置) -> 当前工作目录(CWD)
    """
    # 1. 环境变量 (最高优先级，通常用于强制指定)
    env_path = os.getenv("KINGDEEAI_CONFIG_PATH") or os.getenv("CONFIG_FILE_PATH")
    if env_path:
        return str(Path(env_path).expanduser().resolve())

    # 2. 项目根目录 (原先的兜底逻辑提到这里)
    # 假设项目结构固定，根目录位于当前文件的向上 3 级
    # 建议：如果你的文件层级变了，记得修改 parents[3] 的数字
    project_root = Path(__file__).resolve().parents[2]
    root_candidate = project_root / "conf.yaml"

    # 如果根目录下存在配置文件，直接使用
    if root_candidate.exists():
        return str(root_candidate)

    # 3. 当前工作目录 (最后尝试)
    # 只有当根目录没有文件时，才去检查执行命令的当前目录
    cwd_candidate = Path.cwd() / "conf.yaml"
    if cwd_candidate.exists():
        return str(cwd_candidate.resolve())

    # 4. 如果都不存在，默认返回根目录的路径（方便报错时指向预期位置）
    return str(root_candidate)


def _get_llm_type_config_keys() -> dict[str, str]:
    """LLM 类型到配置键的映射。"""
    return {
        "reasoning": "REASONING_MODEL",
        "basic": "BASIC_MODEL",
        "vision": "VISION_MODEL",
        "code": "CODE_MODEL",
    }


def _get_env_llm_conf(llm_type: str) -> Dict[str, Any]:
    """从环境变量中读取某类 LLM 的配置。"""
    prefix = f"{llm_type.upper()}_MODEL__"
    conf: Dict[str, Any] = {}
    for key, value in os.environ.items():
        if key.startswith(prefix):
            conf_key = key[len(prefix) :].lower()
            conf[conf_key] = value
    return conf


def _create_llm_use_conf(llm_type: LLMType, conf: Dict[str, Any]) -> BaseChatModel:
    """根据配置创建 LLM 实例。"""
    llm_type_config_keys = _get_llm_type_config_keys()
    config_key = llm_type_config_keys.get(llm_type)
    if not config_key:
        raise ValueError(f"未知的 LLM 类型: {llm_type}")

    llm_conf = conf.get(config_key, {})
    if not isinstance(llm_conf, dict):
        raise ValueError(f"LLM 类型 {llm_type} 的配置无效: {llm_conf}")

    env_conf = _get_env_llm_conf(llm_type)
    merged_conf = {**llm_conf, **env_conf}

    allowed_keys_lower = {k.lower() for k in ALLOWED_LLM_CONFIG_KEYS}
    unexpected_keys = [
        key for key in list(merged_conf.keys()) if key.lower() not in allowed_keys_lower
    ]
    for key in unexpected_keys:
        merged_conf.pop(key, None)
        logger.warning(
            "移除了非法的 LLM 配置键 '%s'。该键不是有效的 LLM 参数，可能被放在了错误的位置。",
            key,
        )

    if "token_limit" in merged_conf:
        merged_conf.pop("token_limit")

    if not merged_conf:
        raise ValueError(f"未找到 LLM 类型 {llm_type} 的有效配置")

    if "max_retries" not in merged_conf:
        merged_conf["max_retries"] = 3

    verify_ssl = merged_conf.pop("verify_ssl", True)
    if not verify_ssl:
        merged_conf["http_client"] = httpx.Client(verify=False)
        merged_conf["http_async_client"] = httpx.AsyncClient(verify=False)

    if "base_url" in merged_conf and "dashscope." in str(merged_conf["base_url"]):
        if llm_type == "reasoning":
            merged_conf["extra_body"] = {"enable_thinking": True}
        else:
            merged_conf["extra_body"] = {"enable_thinking": False}
        return ChatDashscope(**merged_conf)

    return ChatOpenAI(**merged_conf)


def get_llm_by_type(llm_type: LLMType) -> BaseChatModel:
    """获取指定类型的 LLM（带缓存）。"""
    if llm_type in _llm_cache:
        return _llm_cache[llm_type]

    conf = load_yaml_config(_get_config_file_path())
    llm = _create_llm_use_conf(llm_type, conf)
    _llm_cache[llm_type] = llm
    return llm

