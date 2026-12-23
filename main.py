"""AstrBot 插件入口：CloudGameUID 云游戏统一自动化助手。"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, MessageEventResult, filter
from astrbot.api.event.filter import CustomFilter
from astrbot.api.star import Context, Star

from .CloudGameUID.cloudgameuid_webserver import UserWebServer
from .CloudGameUID.compat import config as compat_config, subscribe as compat_subscribe, sv as compat_sv
from .CloudGameUID.compat.bot import Bot as CompatBot
from .CloudGameUID.compat.event import Event as CompatEvent
from .CloudGameUID.compat.scheduler import scheduler
from .CloudGameUID.compat.segment import to_components


class CloudGameCommandFilter(CustomFilter):
    """只有命中云游戏指令的消息才唤醒插件，普通聊天不受影响。"""

    def filter(self, event: AstrMessageEvent, cfg: Any) -> bool:
        return compat_sv.has_match(event.get_message_str())


class CloudGameUIDPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig | None = None) -> None:
        super().__init__(context)
        self.config = config
        self._web_server = UserWebServer()
        self._modules_loaded = False

    # ── 生命周期 ──

    async def initialize(self) -> None:
        compat_config.bind_config(self.config)
        compat_subscribe.bind_context(self.context)

        self._load_modules()

        # 管理控制台 Web API（Dashboard 鉴权）
        try:
            from .CloudGameUID.cloudgameuid_manager import get_admin_controller
            from .CloudGameUID.cloudgameuid_manager.astrobot_admin_api import (
                register_cgm_admin_web_api,
            )

            register_cgm_admin_web_api(self.context, get_admin_controller())
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 注册管理控制台 Web API 失败: {exc}")

        # 定时自动每日：启动调度器并按配置同步计划
        scheduler.start()
        try:
            from .CloudGameUID.cloudgameuid_manager import init_manager_schedules

            init_manager_schedules()
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 同步 CloudGameManager 自动每日计划失败: {exc}")
        try:
            from .CloudGameUID.cloudgameuid_okww import sync_okww_auto_daily_schedule
            from .CloudGameUID.cloudgameuid_sra import sync_sra_auto_daily_schedule

            sync_okww_auto_daily_schedule()
            sync_sra_auto_daily_schedule()
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 同步旧版直连自动每日计划失败: {exc}")

        # 内置用户网页服务（群聊登录页 / 个人任务配置页）
        try:
            from .CloudGameUID.cloudgameuid_config.cg_config import (
                get_cgm_web_host,
                get_cgm_web_port,
            )

            await self._web_server.start(get_cgm_web_host(), get_cgm_web_port())
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 启动内置用户网页服务失败: {exc}")

        logger.info("[CloudGameUID] 插件初始化完成")

    async def terminate(self) -> None:
        if self._web_server is not None:
            try:
                await self._web_server.stop()
            except Exception as exc:
                logger.warning(f"[CloudGameUID] 停止内置用户网页服务失败: {exc}")
        try:
            await scheduler.shutdown()
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 停止调度器失败: {exc}")
        try:
            from .CloudGameUID.cloudgameuid_core import shutdown_cloudgame

            await shutdown_cloudgame()
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 清理云游戏模块失败: {exc}")
        compat_sv.clear()
        compat_subscribe.bind_context(None)
        compat_config.bind_config(None)
        logger.info("[CloudGameUID] 插件已停止")

    def _load_modules(self) -> None:
        if self._modules_loaded:
            return
        # 导入即注册全部指令处理函数（compat.sv 正则表）
        from .CloudGameUID import (
            cloudgameuid_core,  # noqa: F401
            cloudgameuid_manager,  # noqa: F401
            cloudgameuid_okww,  # noqa: F401
            cloudgameuid_sra,  # noqa: F401
        )

        self._modules_loaded = True

    # ── 消息处理 ──

    @filter.custom_filter(CloudGameCommandFilter)
    async def on_cloudgame_message(
        self, event: AstrMessageEvent
    ) -> AsyncGenerator[MessageEventResult, None]:
        """处理全部云游戏指令（cg / 各游戏触发词 / 旧版直连触发词）。"""
        ev = CompatEvent.from_astrbot(event)
        sink: list[Any] = []
        bot = CompatBot(
            context=self.context,
            unified_msg_origin=event.unified_msg_origin,
            sink=sink,
        )
        try:
            await compat_sv.dispatch(bot, ev)
        except Exception as exc:
            logger.exception(f"[CloudGameUID] 处理云游戏指令失败: {exc}")
        for payload in sink:
            components = to_components(payload)
            if components:
                yield event.chain_result(components)
