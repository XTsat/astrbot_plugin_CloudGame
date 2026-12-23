"""Bot 适配：把旧代码的 ``await bot.send(payload)`` 映射到 AstrBot 的消息发送。

- 命令处理期间的发送：写入 ``sink``，由 main.py 的 handler 统一 ``yield`` 成
  ``MessageEventResult``，这样 AstrBot 会正确记录「已回复」并跳过 LLM。
- 后台/定时发送：走 ``Context.send_message(unified_msg_origin, chain)``。
"""

from __future__ import annotations

from typing import Any

from .segment import build_chain


class Bot:
    def __init__(
        self,
        *,
        context: Any = None,
        unified_msg_origin: str = "",
        sink: list[Any] | None = None,
    ) -> None:
        self.context = context
        self.unified_msg_origin = str(unified_msg_origin or "")
        self.sink = sink if sink is not None else []

    async def send(self, payload: Any) -> bool:
        """命令处理期间的发送：暂存到 sink，等 handler 结束后按顺序 yield。"""
        self.sink.append(payload)
        return True

    async def send_background(self, payload: Any) -> bool:
        """主动发送（定时任务 / 网页回调等），不依赖当前消息事件。"""
        if self.context is None or not self.unified_msg_origin:
            return False
        chain = build_chain(payload)
        return bool(await self.context.send_message(self.unified_msg_origin, chain))


__all__ = ["Bot"]
