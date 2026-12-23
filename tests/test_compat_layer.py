from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from CloudGameUID.compat import config as compat_config
from CloudGameUID.compat import subscribe as compat_subscribe
from CloudGameUID.compat import sv as sv_mod
from CloudGameUID.compat.config import GSC, GsStrConfig, StringConfig, bind_config

from tests.support import FakeAstrBotWeb, FakeWebContext


class CompatSVRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        sv_mod.clear()

    def tearDown(self) -> None:
        sv_mod.clear()

    def test_register_match_and_dispatch_in_priority_order(self):
        calls: list[tuple[str, dict]] = []

        async def low_priority(bot, ev):
            calls.append(("low", dict(ev.regex_dict)))

        async def high_priority(bot, ev):
            calls.append(("high", dict(ev.regex_dict)))

        sv_mod.SV("低优先级", priority=9).on_regex(r"^cg(?P<action>队列|状态)")(low_priority)
        sv_mod.SV("高优先级", priority=1).on_regex(r"^cg(?P<action>队列)")(high_priority)

        self.assertTrue(sv_mod.has_match("cg队列"))
        self.assertTrue(sv_mod.has_match("cg状态"))
        self.assertFalse(sv_mod.has_match("你好"))
        self.assertFalse(sv_mod.has_match(""))
        self.assertFalse(sv_mod.has_match("cg图好看"))

        ev = SimpleNamespace(raw_text="cg队列", regex_dict={})
        matched = asyncio.run(sv_mod.dispatch(bot=None, ev=ev))
        self.assertTrue(matched)
        self.assertEqual(calls, [("high", {"action": "队列"}), ("low", {"action": "队列"})])

        # Non-matching message dispatches nothing
        calls.clear()
        ev_other = SimpleNamespace(raw_text="你好", regex_dict={})
        self.assertFalse(asyncio.run(sv_mod.dispatch(bot=None, ev=ev_other)))
        self.assertEqual(calls, [])

    def test_reregistering_same_handler_replaces_instead_of_duplicating(self):
        async def handler(bot, ev):
            return None

        sv_mod.SV("旧").on_regex(r"^old")(handler)
        sv_mod.SV("新").on_regex(r"^new")(handler)

        self.assertEqual(len(sv_mod._HANDLERS), 1)
        self.assertEqual(sv_mod._HANDLERS[0].name, "新")
        self.assertTrue(sv_mod.has_match("new"))
        self.assertFalse(sv_mod.has_match("old"))

    def test_clear_empties_registry(self):
        async def handler(bot, ev):
            return None

        sv_mod.SV("x").on_regex(r"^x")(handler)
        self.assertTrue(sv_mod.has_match("x"))
        sv_mod.clear()
        self.assertFalse(sv_mod.has_match("x"))
        self.assertEqual(sv_mod._HANDLERS, [])


class CompatConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        bind_config(None)

    def tearDown(self) -> None:
        bind_config(None)

    def test_gsc_exposes_title_and_kw_compat_markers(self):
        entry = GSC(
            "帮助图配色主题",
            "desc",
            "红黑",
            secret=True,
            options=["红黑", "蓝紫"],
            min_value=1,
            max_value=9,
        )
        self.assertEqual(entry.title, "帮助图配色主题")
        self.assertEqual(
            entry.kw,
            {"secret": True, "options": ["红黑", "蓝紫"], "min_value": 1, "max_value": 9},
        )
        plain = GsStrConfig("触发词", "desc", "cg")
        self.assertEqual(plain.kw, {})
        self.assertEqual(plain.title, "触发词")

    def test_nested_config_read_write_and_default_fallback(self):
        class _FakeAstrBotConfig(dict):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.saved = 0

            def save_config(self) -> None:
                self.saved += 1

        fake_config = _FakeAstrBotConfig(
            {
                "CloudGameUID": {
                    "general": {"CGTrigger": "cloud"},
                    "server": {"CGMServerUrl": "http://127.0.0.1:15080"},
                }
            }
        )
        store = StringConfig(
            "CloudGameUID",
            Path("/nonexistent/config.json"),
            {
                "CGTrigger": GsStrConfig("触发词", "desc", "cg"),
                "CGMServerUrl": GsStrConfig("地址", "desc", ""),
                "CGMissing": GsStrConfig("缺失键", "desc", "fallback"),
            },
        )
        bind_config(fake_config)

        # Values are looked up anywhere in the nested AstrBot config tree
        self.assertEqual(store.get_config("CGTrigger").data, "cloud")
        self.assertEqual(store.get_config("CGMServerUrl").data, "http://127.0.0.1:15080")
        # Missing keys fall back to the declared default
        self.assertEqual(store.get_config("CGMissing").data, "fallback")

        # set_value (alias of set_config) writes back to the same nested location and saves
        store.set_value("CGTrigger", "ok")
        self.assertEqual(fake_config["CloudGameUID"]["general"]["CGTrigger"], "ok")
        self.assertEqual(fake_config.saved, 1)

        store.get_config("CGMServerUrl").set_data("http://x")
        self.assertEqual(fake_config["CloudGameUID"]["server"]["CGMServerUrl"], "http://x")

        # Unknown keys are written at the root so the value stays readable
        store.set_config("BrandNewKey", 1)
        self.assertEqual(fake_config["BrandNewKey"], 1)

    def test_unbound_config_reads_and_writes_defaults(self):
        store = StringConfig(
            "CloudGameUID",
            Path("/nonexistent/config.json"),
            {"CGTrigger": GsStrConfig("触发词", "desc", "cg")},
        )
        bind_config(None)
        self.assertEqual(store.get_config("CGTrigger").data, "cg")
        store.set_config("CGTrigger", "changed")
        self.assertEqual(store.get_config("CGTrigger").data, "changed")


class CompatSubscribeStoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_add_match_update_delete_persist_and_send(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            with patch.object(compat_subscribe, "get_plugin_data_dir", lambda *_a, **_k: data_dir):
                store = compat_subscribe._SubscribeStore()
                ev = SimpleNamespace(
                    user_id="10001",
                    user_type="group",
                    group_id="88888",
                    bot_id="onebot",
                    bot_self_id="999000",
                    WS_BOT_ID="ws_1",
                    msg_id="m1",
                    unified_msg_origin="aiocqhttp:GroupMessage:88888",
                )
                row = await store.add_subscribe(
                    "single",
                    "[云游戏CGM自动每日][okww]okww_10001",
                    ev,
                    extra_message="okww:大号",
                    uid="okww_10001",
                )
                self.assertEqual(row.id, 1)
                self.assertEqual(row.user_id, "10001")
                self.assertEqual(row.user_type, "group")
                self.assertEqual(row.group_id, "88888")
                self.assertEqual(row.umo, "aiocqhttp:GroupMessage:88888")
                self.assertEqual(row.WS_BOT_ID, "ws_1")

                rows = await store.get_subscribe("[云游戏CGM自动每日][okww]okww_10001", uid="okww_10001")
                self.assertEqual([r.id for r in rows], [1])
                self.assertEqual(await store.get_subscribe("[云游戏CGM自动每日][okww]okww_10001", uid="other"), [])
                self.assertEqual(len(store.match({"user_id": "10001"})), 1)

                updated = await store.update_rows(
                    {"task_name": "[云游戏CGM自动每日][okww]okww_10001", "uid": "okww_10001"},
                    {"task_name": "[云游戏CGM自动每日][okww]okww_10002", "uid": "okww_10002", "WS_BOT_ID": "ws_2"},
                )
                self.assertEqual(updated, 1)
                self.assertEqual(store.rows[0].uid, "okww_10002")
                self.assertEqual(store.rows[0].WS_BOT_ID, "ws_2")

                # Persisted to disk and reloadable by a fresh store
                self.assertTrue((data_dir / "subscriptions.json").is_file())
                reloaded = compat_subscribe._SubscribeStore()
                loaded = reloaded.match({})
                self.assertEqual(len(loaded), 1)
                self.assertEqual(loaded[0].task_name, "[云游戏CGM自动每日][okww]okww_10002")
                self.assertEqual(loaded[0].WS_BOT_ID, "ws_2")

                # delete_subscribe filters by task/uid/user
                self.assertEqual(
                    await store.delete_subscribe(
                        "single",
                        "[云游戏CGM自动每日][okww]okww_10002",
                        uid="okww_10002",
                    ),
                    1,
                )
                self.assertEqual(store.rows, [])

    async def test_send_hook_and_missing_context_errors(self):
        sent: list[tuple[str, object]] = []

        async def hook(umo, payload):
            sent.append((umo, payload))
            return "sent"

        row = compat_subscribe.SubscribeRow(id=1, umo="aiocqhttp:GroupMessage:88888")
        compat_subscribe.bind_send_hook(hook)
        try:
            self.assertEqual(await row.send("hello"), "sent")
            self.assertEqual(sent, [("aiocqhttp:GroupMessage:88888", "hello")])
        finally:
            compat_subscribe.bind_send_hook(None)

        compat_subscribe.bind_context(None)
        with self.assertRaises(RuntimeError):
            await compat_subscribe.send_to_umo("aiocqhttp:GroupMessage:88888", "hello")
        with self.assertRaises(RuntimeError):
            await compat_subscribe.send_to_umo("", "hello")

    async def test_subscribe_model_class_delegates_to_global_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(compat_subscribe, "get_plugin_data_dir", lambda *_a, **_k: Path(tmp)):
                compat_subscribe.gs_subscribe.clear()
                try:
                    compat_subscribe.gs_subscribe.rows.append(
                        compat_subscribe.SubscribeRow(id=5, task_name="t", uid="u", user_id="1")
                    )
                    rows = await compat_subscribe.Subscribe.get_all_data()
                    self.assertEqual([r.id for r in rows], [5])
                    self.assertEqual(
                        await compat_subscribe.Subscribe.update_data_by_data(
                            {"task_name": "t", "uid": "u"},
                            {"extra_message": "m"},
                        ),
                        1,
                    )
                    self.assertEqual(rows[0].extra_message, "m")
                    self.assertEqual(await compat_subscribe.Subscribe.delete_row(id=5), 1)
                    self.assertEqual(compat_subscribe.gs_subscribe.rows, [])
                finally:
                    compat_subscribe.gs_subscribe.clear()


class _FakeAdminController:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.fail_connection = False

    def get_connection_info(self):
        return {"server_url": "http://127.0.0.1:15080"}

    def update_connection(self, payload):
        self.calls.append(("update_connection", payload))
        if self.fail_connection:
            return False, "地址必须以 http:// 或 https:// 开头", {}
        return True, "连接配置已保存", {"server_url": payload.get("server_url")}

    async def test_connection(self):
        return True, "连接成功", {"connected": True}

    async def get_overview(self):
        return {"connected": True}

    async def get_manager_update_status(self):
        return True, "ok", {"mode": "docker_overlay"}

    async def check_manager_update(self):
        return True, "发现 CloudGameManager 新版本", {"update_available": True}

    async def apply_manager_update(self, body):
        self.calls.append(("apply_manager_update", body))
        return True, "已启动", {"job_id": "j1"}

    async def list_catalog(self):
        return True, "ok", []

    async def get_native_status(self):
        return True, "ok", {"available": True}

    async def get_game_config(self, game_id):
        return True, "ok", {"game_id": game_id, "transport_mode": "browser"}

    async def update_game_config(self, game_id, body):
        self.calls.append(("update_game_config", game_id, body))
        return True, "已保存", {"game_id": game_id, **(body or {})}

    async def game_action(self, game_id, action, body):
        self.calls.append(("game_action", game_id, action, body))
        return True, f"已创建 {game_id} {action} 任务", {"job_id": "j2"}

    async def get_job_status(self, job_id, include_logs=True):
        return True, "ok", {"job": {"job_id": job_id}, "logs": []}

    def list_schedules(self):
        return [{"game_id": "okww"}]

    def update_schedule(self, game_id, body):
        self.calls.append(("update_schedule", game_id, body))
        return True, "已保存", {"game_id": game_id}

    def migrate_legacy_okww(self):
        return True, "ok", {"imported": 0, "skipped": 0}

    async def list_accounts(self, game_id="", only_auto_daily=False):
        self.calls.append(("list_accounts", game_id, only_auto_daily))
        return {"accounts": [], "total_accounts": 0}

    async def set_account_auto_daily(self, body):
        self.calls.append(("set_account_auto_daily", body))
        return True, "ok", {"auto_daily": True}

    async def remove_account(self, body):
        self.calls.append(("remove_account", body))
        return True, "ok", {"removed": 1}

    async def remove_subscription(self, body):
        self.calls.append(("remove_subscription", body))
        return True, "ok", {"deleted": 1}


class AstrBotAdminApiTests(unittest.IsolatedAsyncioTestCase):
    def _load(self):
        from CloudGameUID.cloudgameuid_manager import astrobot_admin_api

        return astrobot_admin_api

    async def test_registers_get_post_routes_and_wraps_controller_results(self):
        astro = self._load()
        controller = _FakeAdminController()
        web = FakeAstrBotWeb()
        context = FakeWebContext()

        with patch.dict(sys.modules, web.module_stubs()):
            ok = astro.register_cgm_admin_web_api(context, controller)
        self.assertTrue(ok)
        self.assertGreaterEqual(len(context.registrations), 20)

        prefix = astro.ROUTE_PREFIX
        self.assertEqual(prefix, "/astrbot_plugin_CloudGame/admin")
        for route, handler, methods, desc in context.registrations:
            self.assertTrue(route.startswith(prefix + "/"), route)
            self.assertTrue(desc, f"missing description for {route}")
            self.assertTrue(methods)
            self.assertTrue(set(methods) <= {"GET", "POST"}, f"{route}: {methods}")

        routes = context.routes

        # GET /overview -> json_response({status: ok, message, data})
        res = await routes[("GET", f"{prefix}/overview")]()
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["data"], {"connected": True})
        self.assertEqual(res.status_code, 200)

        # POST /connection reads the JSON body through the astrbot request proxy
        web.request.set_body({"server_url": "http://127.0.0.1:15080"})
        res = await routes[("POST", f"{prefix}/connection")]()
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["message"], "连接配置已保存")
        self.assertEqual(controller.calls[-1], ("update_connection", {"server_url": "http://127.0.0.1:15080"}))

        # Controller failure triple -> error_response(status_code=400)
        controller.fail_connection = True
        web.request.set_body({"server_url": "localhost"})
        res = await routes[("POST", f"{prefix}/connection")]()
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res["status"], "error")
        self.assertIn("http://", res["message"])
        controller.fail_connection = False

        # GET /accounts forwards query filters to the controller
        web.request.query = {"game_id": "okww", "only_auto_daily": "true"}
        res = await routes[("GET", f"{prefix}/accounts")]()
        web.request.query = {}
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["data"]["total_accounts"], 0)
        self.assertEqual(controller.calls[-1], ("list_accounts", "okww", True))

        # GET/POST /games/{game_id}/config pass the path parameter and JSON body
        res = await routes[("GET", f"{prefix}/games/<game_id>/config")]("m7a")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["data"]["game_id"], "m7a")

        web.request.set_body({"transport_mode": "native"})
        res = await routes[("POST", f"{prefix}/games/<game_id>/config")]("okww")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(controller.calls[-1], ("update_game_config", "okww", {"transport_mode": "native"}))

        # POST /games/{game_id}/install forwards body; /start passes None body
        web.request.set_body({"branch": "main", "transport_mode": "native"})
        res = await routes[("POST", f"{prefix}/games/<game_id>/install")]("okef")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["data"]["job_id"], "j2")
        self.assertEqual(
            controller.calls[-1],
            ("game_action", "okef", "install", {"branch": "main", "transport_mode": "native"}),
        )

        web.request.set_body({})
        await routes[("POST", f"{prefix}/games/<game_id>/start")]("okef")
        self.assertEqual(controller.calls[-1], ("game_action", "okef", "start", None))

        # POST /games/{game_id}/uninstall defaults keep_data=True
        web.request.set_body({})
        res = await routes[("POST", f"{prefix}/games/<game_id>/uninstall")]("okef")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(controller.calls[-1], ("game_action", "okef", "uninstall", {"keep_data": True}))

        # POST /manager/update/apply forwards the body
        web.request.set_body({"restart": True})
        res = await routes[("POST", f"{prefix}/manager/update/apply")]()
        self.assertEqual(res["status"], "ok")
        self.assertEqual(controller.calls[-1], ("apply_manager_update", {"restart": True}))

    @unittest.skipUnless(
        importlib.util.find_spec("astrbot") is None,
        "AstrBot installed; unavailable-bridge fallback is not reachable",
    )
    def test_returns_false_when_astrbot_web_is_unavailable(self):
        astro = self._load()
        context = FakeWebContext()
        self.assertFalse(astro.register_cgm_admin_web_api(context, _FakeAdminController()))
        self.assertEqual(context.registrations, [])


if __name__ == "__main__":
    unittest.main()
