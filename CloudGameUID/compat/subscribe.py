"""自动每日推送订阅存储：代替 gsuid_core 的 ``Subscribe`` / ``gs_subscribe``。

旧代码只需要「按 (task_name, uid) 存一条推送目标（会话 umo + 群/私聊信息）」，
并在定时自动每日开始时按记录主动推送消息。这里用插件数据目录下的 JSON 文件
持久化，推送走 AstrBot 的 ``Context.send_message(unified_msg_origin, chain)``。
"""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import Any

from .logger import logger
from .paths import get_plugin_data_dir
from .segment import build_chain

_FIELDS = (
    "id",
    "task_name",
    "uid",
    "user_id",
    "user_type",
    "group_id",
    "bot_id",
    "bot_self_id",
    "WS_BOT_ID",
    "msg_id",
    "extra_message",
    "umo",
)

_CONTEXT: Any = None
_SEND_HOOK: Any = None


def bind_context(context: Any) -> None:
    """绑定 AstrBot ``Context``，供订阅记录主动发送消息。"""
    global _CONTEXT
    _CONTEXT = context


def bind_send_hook(hook: Any) -> None:
    """注入自定义发送函数（签名 ``async (umo, payload) -> Any``），测试用。"""
    global _SEND_HOOK
    _SEND_HOOK = hook


async def send_to_umo(umo: str, payload: Any) -> Any:
    if _SEND_HOOK is not None:
        return await _SEND_HOOK(umo, payload)
    if _CONTEXT is None or not umo:
        raise RuntimeError("订阅推送未绑定 AstrBot Context 或缺少会话 umo")
    return await _CONTEXT.send_message(umo, build_chain(payload))


class SubscribeRow:
    def __init__(self, **kwargs: Any) -> None:
        for field_name in _FIELDS:
            default: Any = 0 if field_name == "id" else ""
            setattr(self, field_name, kwargs.get(field_name, default))
        self.id = int(self.id or 0)

    def to_dict(self) -> dict[str, Any]:
        return {field_name: getattr(self, field_name) for field_name in _FIELDS}

    async def send(self, payload: Any) -> Any:
        return await send_to_umo(str(self.umo), payload)

    def __repr__(self) -> str:
        return f"SubscribeRow(id={self.id}, task_name={self.task_name!r}, uid={self.uid!r})"


class Subscribe:
    """对齐 gsuid_core ``Subscribe`` 模型上的静态方法。"""

    @classmethod
    async def get_all_data(cls) -> list[SubscribeRow]:
        return list(gs_subscribe.rows)

    @classmethod
    async def select_rows(cls, **filters: Any) -> list[SubscribeRow]:
        return gs_subscribe.match(filters)

    @classmethod
    async def delete_row(cls, **filters: Any) -> int:
        return await gs_subscribe.delete_rows(filters)

    @classmethod
    async def update_data_by_data(cls, select_data: dict[str, Any], update_data: dict[str, Any]) -> int:
        return await gs_subscribe.update_rows(select_data, update_data)


class _SubscribeStore:
    def __init__(self) -> None:
        self.rows: list[SubscribeRow] = []
        self._loaded = False
        self._lock = threading.Lock()

    @property
    def _path(self) -> Path:
        return get_plugin_data_dir() / "subscriptions.json"

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        path = self._path
        if not path.is_file():
            return
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 读取自动每日订阅存储失败，已忽略: {exc}")
            return
        rows: list[SubscribeRow] = []
        for item in raw if isinstance(raw, list) else []:
            if isinstance(item, dict):
                rows.append(SubscribeRow(**item))
        self.rows = rows

    def _save(self) -> None:
        path = self._path
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps([row.to_dict() for row in self.rows], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            tmp.replace(path)
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 保存自动每日订阅存储失败: {exc}")

    def match(self, filters: dict[str, Any]) -> list[SubscribeRow]:
        self._ensure_loaded()
        result: list[SubscribeRow] = []
        for row in self.rows:
            ok = True
            for key, expected in filters.items():
                if expected is None:
                    continue
                if str(getattr(row, key, "")) != str(expected):
                    ok = False
                    break
            if ok:
                result.append(row)
        return result

    async def get_subscribe(self, task_name: str, uid: str | None = None) -> list[SubscribeRow]:
        filters: dict[str, Any] = {"task_name": task_name}
        if uid is not None:
            filters["uid"] = uid
        return self.match(filters)

    async def add_subscribe(
        self,
        sub_type: str,
        task_name: str,
        ev: Any = None,
        *,
        extra_message: str = "",
        uid: str = "",
    ) -> SubscribeRow:
        self._ensure_loaded()
        with self._lock:
            next_id = max((row.id for row in self.rows), default=0) + 1
            row = SubscribeRow(
                id=next_id,
                task_name=task_name,
                uid=uid,
                user_id=getattr(ev, "user_id", "") if ev is not None else "",
                user_type=getattr(ev, "user_type", "direct") if ev is not None else "direct",
                group_id=getattr(ev, "group_id", "") if ev is not None else "",
                bot_id=getattr(ev, "bot_id", "") if ev is not None else "",
                bot_self_id=getattr(ev, "bot_self_id", "") if ev is not None else "",
                WS_BOT_ID=getattr(ev, "WS_BOT_ID", "") if ev is not None else "",
                msg_id=getattr(ev, "msg_id", "") if ev is not None else "",
                extra_message=extra_message,
                umo=getattr(ev, "unified_msg_origin", "") if ev is not None else "",
            )
            self.rows.append(row)
            self._save()
        return row

    async def delete_subscribe(
        self,
        sub_type: str,
        task_name: str,
        ev: Any = None,
        *,
        uid: str = "",
    ) -> int:
        filters: dict[str, Any] = {"task_name": task_name}
        if uid:
            filters["uid"] = uid
        if ev is not None and getattr(ev, "user_id", ""):
            filters["user_id"] = getattr(ev, "user_id", "")
        return await self.delete_rows(filters)

    async def delete_rows(self, filters: dict[str, Any]) -> int:
        self._ensure_loaded()
        with self._lock:
            targets = {id(row) for row in self.match(filters)}
            before = len(self.rows)
            self.rows = [row for row in self.rows if id(row) not in targets]
            deleted = before - len(self.rows)
            if deleted:
                self._save()
        return deleted

    async def update_rows(self, select_data: dict[str, Any], update_data: dict[str, Any]) -> int:
        self._ensure_loaded()
        with self._lock:
            targets = self.match(select_data)
            for row in targets:
                for key, value in update_data.items():
                    if key in _FIELDS:
                        setattr(row, key, value)
            if targets:
                self._save()
        return len(targets)

    def clear(self) -> None:
        self.rows = []
        self._loaded = True


gs_subscribe = _SubscribeStore()

__all__ = [
    "Subscribe",
    "SubscribeRow",
    "bind_context",
    "bind_send_hook",
    "gs_subscribe",
    "send_to_umo",
]
