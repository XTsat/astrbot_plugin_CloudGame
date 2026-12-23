"""消息段适配：把旧代码里的 ``MessageSegment`` 用法映射到 AstrBot 消息组件。

AstrBot 环境下生成 ``astrbot.api.message_components`` 组件；独立单测环境
（未安装 AstrBot）退回纯 dict 结构，保持与旧测试断言一致。
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

_COMP_CACHE: Any = None


def _comp() -> Any:
    global _COMP_CACHE
    if _COMP_CACHE is None:
        try:  # pragma: no cover - AstrBot runtime always provides this module
            import astrbot.api.message_components as comp

            _COMP_CACHE = comp
        except Exception:  # standalone test environment
            _COMP_CACHE = False
    return _COMP_CACHE or None


def _looks_like_path(text: str) -> bool:
    if not text or "\n" in text or len(text) > 512:
        return False
    try:
        return Path(text).is_file()
    except OSError:
        return False


def _is_base64(text: str) -> bool:
    if len(text) < 16:
        return False
    try:
        base64.b64decode(text, validate=True)
        return True
    except Exception:
        return False


class MessageSegment:
    """``gsuid_core.segment.MessageSegment`` 的最小子集：at / text / image / node。"""

    @staticmethod
    def at(user_id: str) -> Any:
        comp = _comp()
        if comp is not None:
            return comp.At(qq=str(user_id))
        return {"type": "at", "data": str(user_id)}

    @staticmethod
    def text(content: str) -> Any:
        comp = _comp()
        if comp is not None:
            return comp.Plain(str(content))
        return {"type": "text", "data": str(content)}

    @staticmethod
    def image(data: Any) -> Any:
        comp = _comp()
        if comp is None:
            return {"type": "image", "data": data}
        if isinstance(data, (bytes, bytearray)):
            return comp.Image.fromBytes(bytes(data))
        text = str(data)
        if text.startswith("base64://"):
            return comp.Image(file=text)
        if text.startswith(("http://", "https://")):
            return comp.Image.fromURL(text)
        if _looks_like_path(text):
            return comp.Image.fromFileSystem(text)
        if _is_base64(text):
            return comp.Image.fromBase64(text)
        return comp.Image(file=text)

    @staticmethod
    def node(content_list: Any) -> Any:
        comp = _comp()
        if comp is None:
            return {"type": "node", "data": list(content_list)}
        items = list(content_list)
        plain_parts = [item if not isinstance(item, str) else comp.Plain(item) for item in items]
        return comp.Nodes(nodes=[comp.Node(content=plain_parts)])


def to_components(payload: Any) -> list[Any]:
    """把 ``bot.send`` 的载荷统一成 AstrBot 组件列表。"""
    comp = _comp()
    if payload is None:
        return []
    if isinstance(payload, str):
        return [comp.Plain(payload)] if comp is not None else [{"type": "text", "data": payload}]
    if isinstance(payload, (bytes, bytearray)):
        if comp is not None:
            return [comp.Image.fromBytes(bytes(payload))]
        return [{"type": "image", "data": payload}]
    if isinstance(payload, (list, tuple)):
        result: list[Any] = []
        for item in payload:
            result.extend(to_components(item))
        return result
    if isinstance(payload, dict):
        kind = str(payload.get("type") or "")
        data = payload.get("data")
        if comp is None:
            return [payload]
        if kind == "at":
            return [comp.At(qq=str(data))]
        if kind == "text":
            return [comp.Plain(str(data))]
        if kind == "image":
            return [MessageSegment.image(data)]
        if kind == "node":
            return [MessageSegment.node(data or [])]
        return []
    # 已经是 AstrBot 组件（或其它可透传对象）
    return [payload]


def build_chain(payload: Any) -> Any:
    """构建 ``MessageChain`` 供 ``Context.send_message`` 主动发送。"""
    from astrbot.api.event import MessageChain  # lazy: only available in AstrBot

    return MessageChain(chain=to_components(payload))


__all__ = ["MessageSegment", "build_chain", "to_components"]
