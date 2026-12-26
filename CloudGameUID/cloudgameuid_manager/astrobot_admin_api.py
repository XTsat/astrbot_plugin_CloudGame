"""管理控制台的 AstrBot Web API：把 ``CGMAdminController`` 暴露给 ``views/console`` 页面。

AstrBot 的 bridge 只支持 GET / POST，所以旧 GsCore 版里的 PUT / DELETE 路由
统一改成 POST，参数放 JSON body 或 query。响应沿用旧的 ``{status, message, data}``
结构：bridge 会自动解包非空的 ``data``。
"""

from __future__ import annotations

from typing import Any

from .admin_api import CGMAdminController
from ..compat.logger import logger
from ..compat.paths import PLUGIN_NAME

ROUTE_PREFIX = f"/{PLUGIN_NAME}/admin"


def register_cgm_admin_web_api(context: Any, controller: CGMAdminController) -> bool:
    """把管理控制台后端接口注册到 AstrBot（需要 Dashboard 登录态）。"""
    try:
        from astrbot.api.web import error_response, json_response, request
    except Exception as exc:  # pragma: no cover - only outside AstrBot runtime
        logger.warning(f"[CloudGameManager] 无法导入 astrbot.api.web，跳过管理台 Web API: {exc}")
        return False

    def _ok(data: Any = None, message: str = "") -> Any:
        return json_response({"status": "ok", "message": message, "data": data})

    def _triple(result: tuple[bool, str, Any]) -> Any:
        ok, message, data = result
        if ok:
            return _ok(data, message)
        return error_response(message or "操作失败", status_code=400)

    async def _body() -> dict[str, Any]:
        try:
            raw = await request.json(default={})
        except Exception:
            return {}
        return raw if isinstance(raw, dict) else {}

    # ── 概览 / 连接配置 ──

    async def api_overview() -> Any:
        return _ok(await controller.get_overview())

    async def api_update_connection() -> Any:
        return _triple(controller.update_connection(await _body()))

    async def api_test_connection() -> Any:
        return _triple(await controller.test_connection())

    async def api_get_settings() -> Any:
        return _ok(controller.get_plugin_settings())

    async def api_update_settings() -> Any:
        return _triple(controller.update_plugin_settings(await _body()))

    async def api_get_queue() -> Any:
        return _triple(await controller.get_queue_snapshot())

    async def api_queue_action() -> Any:
        body = await _body()
        action = str(body.get("action") or "")
        return _triple(await controller.queue_action(action, body))

    # ── CloudGameManager 自更新 ──

    async def api_manager_update_status() -> Any:
        return _triple(await controller.get_manager_update_status())

    async def api_manager_update_check() -> Any:
        return _triple(await controller.check_manager_update())

    async def api_manager_update_apply() -> Any:
        return _triple(await controller.apply_manager_update(await _body()))

    # ── 游戏商店 / 状态 ──

    async def api_catalog() -> Any:
        return _triple(await controller.list_catalog())

    async def api_native_status() -> Any:
        return _triple(await controller.get_native_status())

    async def api_get_game_config(game_id: str) -> Any:
        return _triple(await controller.get_game_config(game_id))

    async def api_check_game_update(game_id: str) -> Any:
        return _triple(await controller.check_game_update(game_id))

    async def api_update_game_config(game_id: str) -> Any:
        return _triple(await controller.update_game_config(game_id, await _body()))

    def _action_handler(action: str, *, with_body: bool) -> Any:
        async def _handler(game_id: str) -> Any:
            payload = await _body() if with_body else None
            return _triple(await controller.game_action(game_id, action, payload))

        return _handler

    async def api_uninstall_game(game_id: str) -> Any:
        payload = await _body()
        payload.setdefault("keep_data", True)
        return _triple(await controller.game_action(game_id, "uninstall", payload))

    async def api_job_status(job_id: str) -> Any:
        return _triple(await controller.get_job_status(job_id, include_logs=True))

    # ── 每日调度 ──

    async def api_list_schedules() -> Any:
        return _ok(controller.list_schedules())

    async def api_update_schedule(game_id: str) -> Any:
        return _triple(controller.update_schedule(game_id, await _body()))

    # ── 旧版迁移 ──

    async def api_migrate_legacy_okww() -> Any:
        return _triple(controller.migrate_legacy_okww())

    # ── 绑定账号 / 自动每日订阅 ──

    async def api_list_accounts() -> Any:
        game_id = str(request.query.get("game_id", "") or "")
        raw_only = str(request.query.get("only_auto_daily", "") or "").lower()
        only_auto_daily = raw_only in {"1", "true", "yes", "on"}
        data = await controller.list_accounts(
            game_id=game_id,
            only_auto_daily=only_auto_daily,
        )
        return _ok(data)

    async def api_set_account_auto_daily() -> Any:
        return _triple(await controller.set_account_auto_daily(await _body()))

    async def api_remove_account() -> Any:
        return _triple(await controller.remove_account(await _body()))

    async def api_remove_subscription() -> Any:
        return _triple(await controller.remove_subscription(await _body()))

    routes: list[tuple[str, Any, list[str], str]] = [
        (f"{ROUTE_PREFIX}/overview", api_overview, ["GET"], "云游戏管理控制台概览"),
        (f"{ROUTE_PREFIX}/connection", api_update_connection, ["POST"], "保存 CloudGameManager 连接配置"),
        (f"{ROUTE_PREFIX}/connection/test", api_test_connection, ["POST"], "测试 CloudGameManager 连通性"),
        (f"{ROUTE_PREFIX}/settings", api_get_settings, ["GET"], "读取插件设置"),
        (f"{ROUTE_PREFIX}/settings", api_update_settings, ["POST"], "保存插件设置"),
        (f"{ROUTE_PREFIX}/queue", api_get_queue, ["GET"], "读取全局共享队列"),
        (f"{ROUTE_PREFIX}/queue/action", api_queue_action, ["POST"], "执行全局队列操作"),
        (f"{ROUTE_PREFIX}/manager/update", api_manager_update_status, ["GET"], "CloudGameManager 更新状态"),
        (
            f"{ROUTE_PREFIX}/manager/update/check",
            api_manager_update_check,
            ["POST"],
            "检查 CloudGameManager 更新",
        ),
        (
            f"{ROUTE_PREFIX}/manager/update/apply",
            api_manager_update_apply,
            ["POST"],
            "应用 CloudGameManager 更新",
        ),
        (f"{ROUTE_PREFIX}/catalog", api_catalog, ["GET"], "CloudGameManager 游戏商店列表"),
        (f"{ROUTE_PREFIX}/native/status", api_native_status, ["GET"], "原生传输通道状态"),
        (f"{ROUTE_PREFIX}/games/<game_id>/config", api_get_game_config, ["GET"], "读取单游戏配置"),
        (f"{ROUTE_PREFIX}/games/<game_id>/update/check", api_check_game_update, ["GET"], "检查游戏更新"),
        (f"{ROUTE_PREFIX}/games/<game_id>/config", api_update_game_config, ["POST"], "保存单游戏配置"),
        (
            f"{ROUTE_PREFIX}/games/<game_id>/install",
            _action_handler("install", with_body=True),
            ["POST"],
            "安装游戏",
        ),
        (
            f"{ROUTE_PREFIX}/games/<game_id>/update",
            _action_handler("update", with_body=True),
            ["POST"],
            "更新游戏",
        ),
        (
            f"{ROUTE_PREFIX}/games/<game_id>/start",
            _action_handler("start", with_body=False),
            ["POST"],
            "启动游戏",
        ),
        (
            f"{ROUTE_PREFIX}/games/<game_id>/stop",
            _action_handler("stop", with_body=False),
            ["POST"],
            "停止游戏",
        ),
        (
            f"{ROUTE_PREFIX}/games/<game_id>/restart",
            _action_handler("restart", with_body=False),
            ["POST"],
            "重启游戏",
        ),
        (f"{ROUTE_PREFIX}/games/<game_id>/uninstall", api_uninstall_game, ["POST"], "卸载游戏"),
        (f"{ROUTE_PREFIX}/jobs/<job_id>", api_job_status, ["GET"], "查询任务状态与日志"),
        (f"{ROUTE_PREFIX}/schedules", api_list_schedules, ["GET"], "列出各游戏每日调度"),
        (f"{ROUTE_PREFIX}/schedules/<game_id>", api_update_schedule, ["POST"], "保存单游戏每日调度"),
        (f"{ROUTE_PREFIX}/migrate-legacy-okww", api_migrate_legacy_okww, ["POST"], "迁移旧版 OK-WW 绑定"),
        (f"{ROUTE_PREFIX}/accounts", api_list_accounts, ["GET"], "列出已绑定账号"),
        (f"{ROUTE_PREFIX}/accounts/auto-daily", api_set_account_auto_daily, ["POST"], "设置账号自动每日"),
        (f"{ROUTE_PREFIX}/accounts/remove", api_remove_account, ["POST"], "移除绑定账号"),
        (f"{ROUTE_PREFIX}/subscriptions/remove", api_remove_subscription, ["POST"], "移除自动每日订阅"),
    ]

    for route, handler, methods, desc in routes:
        context.register_web_api(route, handler, methods, desc)

    logger.info(f"[CloudGameManager] 已注册管理控制台 Web API {len(routes)} 条")
    return True


__all__ = ["ROUTE_PREFIX", "register_cgm_admin_web_api"]
