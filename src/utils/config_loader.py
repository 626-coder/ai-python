"""
配置加载工具：读取 YAML，并支持 $ENV_VAR 形式的环境变量替换。
"""

from __future__ import annotations

import os
from typing import Any, Dict

import yaml


def get_bool_env(name: str, default: bool = False) -> bool:
    """从环境变量中读取布尔类型的值。"""
    val = os.getenv(name)
    if val is None:
        return default
    return str(val).strip().lower() in {"1", "true", "yes", "y", "on"}


def get_str_env(name: str, default: str = "") -> str:
    """从环境变量中读取字符串类型的值。"""
    val = os.getenv(name)
    return default if val is None else str(val).strip()


def get_int_env(name: str, default: int = 0) -> int:
    """从环境变量中读取整数类型的值。"""
    val = os.getenv(name)
    if val is None:
        return default
    try:
        return int(val.strip())
    except ValueError:
        print(f"环境变量 {name} 不是合法整数：{val}，将使用默认值 {default}。")
        return default


def replace_env_vars(value: str) -> str:
    """替换字符串中的环境变量引用。"""
    if not isinstance(value, str):
        return value
    if value.startswith("$"):
        env_var = value[1:]
        return os.getenv(env_var, env_var)
    return value


def process_dict(config: Dict[str, Any]) -> Dict[str, Any]:
    """递归处理字典中的所有值，替换其中的环境变量引用。"""
    if not config:
        return {}
    result: Dict[str, Any] = {}
    for key, value in config.items():
        if isinstance(value, dict):
            result[key] = process_dict(value)
        elif isinstance(value, str):
            result[key] = replace_env_vars(value)
        else:
            result[key] = value
    return result


_config_cache: Dict[str, Dict[str, Any]] = {}


def load_yaml_config(file_path: str) -> Dict[str, Any]:
    """加载并处理 YAML 配置文件（带缓存机制）。"""
    if not os.path.exists(file_path):
        return {}
    if file_path in _config_cache:
        return _config_cache[file_path]

    with open(file_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    processed_config = process_dict(config)
    _config_cache[file_path] = processed_config
    return processed_config

