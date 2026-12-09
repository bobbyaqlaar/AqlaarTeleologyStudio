"""Endpoints come from ``apps/web/config/endpoints.json``, never from a literal.

PB-118. Precedence, decided in the design record and not emergent: a non-empty
environment variable wins, then the file, then an error naming the key. There is
no third rung, so an unset variable cannot silently select one machine's ports.

Credentials are not in that file and are not read here (PB-119).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "apps" / "web" / "config" / "endpoints.json"
)


def _config() -> dict[str, Any]:
    try:
        raw = CONFIG_PATH.read_text()
    except OSError as exc:
        raise RuntimeError(
            f"{CONFIG_PATH} could not be read; endpoints have no other home (PB-118)"
        ) from exc
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{CONFIG_PATH} is not valid JSON: {exc}") from exc
    if not isinstance(loaded, dict):
        raise RuntimeError(
            f"{CONFIG_PATH} must hold an object, got {type(loaded).__name__}"
        )
    return loaded


def endpoint(key: str) -> str:
    """The configured value. Raises, naming the key, when the file lacks it."""
    node: Any = _config()
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise RuntimeError(f"apps/web/config/endpoints.json has no value for {key}")
        node = node[part]
    if not isinstance(node, str) or not node.strip():
        raise RuntimeError(f"apps/web/config/endpoints.json has no value for {key}")
    return node


def endpoint_from_env_or(env_name: str, key: str) -> str:
    """``env_name`` when it is set and non-empty, else the configured value."""
    from_env = os.getenv(env_name)
    if from_env is not None and from_env.strip():
        return from_env
    return endpoint(key)


def port_of(key: str) -> int:
    """The port of a configured URL, validated where it is read."""
    value = endpoint(key)
    try:
        port = urlparse(value).port
    except ValueError as exc:
        raise RuntimeError(f"{key} = {value} carries no usable port: {exc}") from exc
    if port is None:
        raise RuntimeError(f"{key} = {value} is not a URL with a port")
    return port
