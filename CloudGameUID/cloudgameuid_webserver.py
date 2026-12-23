"""内置网页服务：承载群聊网页登录、个人任务配置与旧版 OK-WW 登录页面。

这些页面是发给群成员/个人的一次性外链，需要匿名访问，因此不能挂在
AstrBot Dashboard 的鉴权 API 下。这里在插件进程里起一个独立的 ASGI 服务
（端口由 ``CGMWebPort`` 配置），对外地址通过 ``CGMPublicUrl`` 配置。
"""

from __future__ import annotations

import asyncio
from typing import Any

from .compat.logger import logger


class UserWebServer:
    def __init__(self) -> None:
        self._task: Any = None
        self._shutdown: Any = None
        self._host = ""
        self._port = 0
        self._app: Any = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def port(self) -> int:
        return self._port

    def build_app(self) -> Any:
        """构建挂载了用户路由的 FastAPI 应用（失败返回 None）。"""
        try:
            from fastapi import FastAPI
        except Exception as exc:  # pragma: no cover - AstrBot ships fastapi
            logger.warning(f"[CloudGameUID] 无法导入 fastapi，跳过内置网页服务: {exc}")
            return None

        app = FastAPI(
            title="CloudGameUID User Web",
            docs_url=None,
            redoc_url=None,
            openapi_url=None,
        )
        try:
            from .cloudgameuid_manager import setup_manager_web

            setup_manager_web(app)
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 挂载 CloudGameManager 用户网页路由失败: {exc}")
        try:
            from .cloudgameuid_okww.login_web import register_okww_login_routes

            register_okww_login_routes(app)
        except Exception as exc:
            logger.warning(f"[CloudGameUID] 挂载 OK-WW 登录网页路由失败: {exc}")
        self._app = app
        return app

    async def start(self, host: str, port: int) -> bool:
        if port <= 0:
            logger.info("[CloudGameUID] CGMWebPort=0，未启动内置用户网页服务")
            return False
        if self.running:
            return True
        app = self._app or self.build_app()
        if app is None:
            return False
        try:
            from hypercorn.asyncio import serve
            from hypercorn.config import Config as HyperConfig
        except Exception as exc:  # pragma: no cover - hypercorn ships with quart
            logger.warning(f"[CloudGameUID] 无法导入 hypercorn，跳过内置网页服务: {exc}")
            return False

        config = HyperConfig()
        config.bind = [f"{host}:{port}"]
        config.accesslog = None
        config.errorlog = None
        self._shutdown = asyncio.Event()
        self._host = host
        self._port = port

        async def _serve() -> None:
            try:
                await serve(app, config, shutdown_trigger=self._shutdown.wait)
            except Exception as exc:  # pragma: no cover - bind failures surface here
                logger.error(f"[CloudGameUID] 内置网页服务异常退出({host}:{port}): {exc}")

        self._task = asyncio.create_task(_serve())
        await asyncio.sleep(0)
        if self._task.done():
            self._task = None
            return False
        logger.info(f"[CloudGameUID] 内置用户网页服务已启动: http://{host}:{port}")
        return True

    async def stop(self) -> None:
        if self._shutdown is not None:
            self._shutdown.set()
        task = self._task
        self._task = None
        if task is not None and not task.done():
            try:
                await asyncio.wait_for(task, timeout=5)
            except Exception:
                task.cancel()
        self._shutdown = None


__all__ = ["UserWebServer"]
