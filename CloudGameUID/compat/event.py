"""事件适配：把 AstrBot 的 ``AstrMessageEvent`` 包装成旧代码使用的 ``Event`` 字段集。"""

from __future__ import annotations

from typing import Any

from .logger import logger


class Event:
    """``gsuid_core.models.Event`` 的最小子集。

    旧业务代码里只用到了以下字段：``user_id`` / ``user_pm`` / ``group_id`` /
    ``user_type`` / ``raw_text`` / ``text`` / ``regex_dict`` / ``bot_id`` /
    ``bot_self_id`` / ``msg_id`` / ``WS_BOT_ID``，另外主动推送需要
    ``unified_msg_origin``。
    """

    def __init__(
        self,
        *,
        user_id: str = "",
        user_pm: int = 6,
        group_id: str = "",
        user_type: str = "direct",
        raw_text: str = "",
        bot_id: str = "",
        bot_self_id: str = "",
        msg_id: str = "",
        ws_bot_id: str = "",
        unified_msg_origin: str = "",
    ) -> None:
        self.user_id = str(user_id)
        self.user_pm = int(user_pm)
        self.group_id = str(group_id)
        self.user_type = "group" if user_type == "group" or group_id else "direct"
        self.raw_text = raw_text
        self.text = raw_text
        self.regex_dict: dict[str, str] = {}
        self.bot_id = str(bot_id)
        self.bot_self_id = str(bot_self_id)
        self.msg_id = str(msg_id)
        self.WS_BOT_ID = str(ws_bot_id)
        self.unified_msg_origin = str(unified_msg_origin)

    @classmethod
    def from_astrbot(cls, event: Any) -> Event:
        """从 ``AstrMessageEvent`` 构造适配事件。"""
        group_id = ""
        try:
            group_id = str(event.get_group_id() or "")
        except Exception:
            group_id = ""

        try:
            is_admin = bool(event.is_admin())
        except Exception:
            is_admin = False

        sender_id = str(event.get_sender_id())
        if not is_admin:
            try:
                from ..cloudgameuid_config.cg_config import get_cg_admin_ids

                is_admin = sender_id in get_cg_admin_ids()
            except Exception as exc:
                logger.warning(f"[CloudGameUID] 读取管理员用户 ID 配置失败: {exc}")

        try:
            platform_id = str(event.get_platform_id() or "")
        except Exception:
            platform_id = ""

        message_obj = getattr(event, "message_obj", None)
        msg_id = str(getattr(message_obj, "message_id", "") or "")

        return cls(
            user_id=sender_id,
            user_pm=0 if is_admin else 6,
            group_id=group_id,
            user_type="group" if group_id else "direct",
            raw_text=str(event.get_message_str() or ""),
            bot_id=platform_id,
            bot_self_id=str(event.get_self_id() or ""),
            msg_id=msg_id,
            ws_bot_id=platform_id,
            unified_msg_origin=str(event.unified_msg_origin),
        )


__all__ = ["Event"]
