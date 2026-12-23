"""命令系统适配：代替 gsuid_core 的 ``SV`` 正则注册表。

旧代码里各模块用 ``@sv.on_regex(pattern, block=False)`` 装饰异步处理函数。
这里在导入时把 pattern 与函数收集到注册表，由 main.py 的 AstrBot handler 在
匹配到消息时统一调度；命中判断同时供 AstrBot 自定义过滤器使用，所以只有真正
的云游戏指令才会唤醒机器人，不会影响到 AI 对话。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import re
from typing import Any


@dataclass
class RegexHandler:
    name: str
    pattern: re.Pattern[str]
    func: Callable[..., Any]
    priority: int = 5
    pm: int = 6
    area: str = "ALL"


_HANDLERS: list[RegexHandler] = []
_INDEX: dict[tuple[str, str], int] = {}


class SV:
    """``gsuid_core.sv.SV`` 的最小兼容实现。"""

    def __init__(
        self,
        name: str,
        *,
        pm: int = 6,
        priority: int = 5,
        area: str = "",
        **kwargs: Any,
    ) -> None:
        self.name = name
        self.pm = pm
        self.priority = priority
        self.area = area

    def on_regex(
        self, regex: str | re.Pattern[str], block: bool = False
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        pattern = re.compile(regex) if isinstance(regex, str) else regex

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            key = (getattr(func, "__module__", ""), getattr(func, "__name__", ""))
            handler = RegexHandler(
                name=self.name,
                pattern=pattern,
                func=func,
                priority=self.priority,
                pm=self.pm,
                area=str(self.area or "ALL").upper(),
            )
            if key in _INDEX:
                _HANDLERS[_INDEX[key]] = handler
            else:
                _INDEX[key] = len(_HANDLERS)
                _HANDLERS.append(handler)
            return func

        return decorator


def _ordered_handlers() -> list[RegexHandler]:
    return sorted(_HANDLERS, key=lambda h: h.priority)


def has_match(text: str) -> bool:
    """消息是否命中任意已注册的云游戏指令（供 AstrBot 自定义过滤器使用）。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    for handler in _HANDLERS:
        if handler.pattern.match(raw):
            return True
    return False


def _is_group_event(ev: Any) -> bool:
    if str(getattr(ev, "user_type", "") or "").lower() == "group":
        return True
    return bool(getattr(ev, "group_id", ""))


def _allowed(handler: RegexHandler, ev: Any) -> bool:
    """对齐 gsuid_core SV 的 area / pm 过滤语义。"""
    area = handler.area
    if area in ("ALL", "SV"):
        pass
    elif area == "GROUP":
        if not _is_group_event(ev):
            return False
    elif area == "DIRECT":
        if _is_group_event(ev):
            return False
    user_pm = getattr(ev, "user_pm", 6)
    try:
        if int(user_pm) > int(handler.pm):
            return False
    except (TypeError, ValueError):
        pass
    return True


async def dispatch(bot: Any, ev: Any) -> bool:
    """按优先级把消息分发给所有命中的处理函数。返回是否有命中。"""
    raw = str(getattr(ev, "raw_text", "") or "").strip()
    matched = False
    for handler in _ordered_handlers():
        match = handler.pattern.match(raw)
        if not match:
            continue
        if not _allowed(handler, ev):
            continue
        ev.regex_dict = {k: v for k, v in match.groupdict().items() if v is not None}
        await handler.func(bot, ev)
        matched = True
    return matched


def clear() -> None:
    """清空注册表（插件停用/重载时调用，避免残留旧模块的处理函数）。"""
    _HANDLERS.clear()
    _INDEX.clear()


__all__ = ["SV", "clear", "dispatch", "has_match"]
