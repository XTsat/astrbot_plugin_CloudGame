"""日志适配：AstrBot 运行时使用 ``astrbot.api.logger``，独立单测环境退化为空实现。"""

from __future__ import annotations


class _NullLogger:
    def debug(self, *args, **kwargs) -> None:
        pass

    def info(self, *args, **kwargs) -> None:
        pass

    def warning(self, *args, **kwargs) -> None:
        pass

    def error(self, *args, **kwargs) -> None:
        pass

    def exception(self, *args, **kwargs) -> None:
        pass


try:  # pragma: no cover - AstrBot runtime always provides this module
    from astrbot.api import logger as logger
except Exception:  # standalone tests without AstrBot installed
    logger = _NullLogger()


__all__ = ["logger"]
