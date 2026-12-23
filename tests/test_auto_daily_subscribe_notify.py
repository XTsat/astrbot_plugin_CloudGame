from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any
import tempfile
import unittest

from tests.support import (
    DummyLogger,
    load_modules,
    logger_stubs,
    plugin_paths_stubs,
    stub_module,
)


class _RecordingLogger(DummyLogger):
    def __init__(self) -> None:
        self.infos: list[str] = []
        self.warnings: list[str] = []

    def info(self, msg, *args, **kwargs):
        self.infos.append(str(msg))

    def warning(self, msg, *args, **kwargs):
        self.warnings.append(str(msg))


def _make_event(
    *,
    user_id: str = "10001",
    user_type: str = "group",
    group_id: str | None = "88888",
    bot_id: str = "onebot",
    bot_self_id: str = "999000",
    ws_bot_id: str | None = "ws_live",
    msg_id: str | None = "msg_1",
    umo: str = "",
    user_pm: int = 6,
) -> SimpleNamespace:
    return SimpleNamespace(
        user_id=user_id,
        user_type=user_type,
        group_id=group_id,
        bot_id=bot_id,
        bot_self_id=bot_self_id,
        WS_BOT_ID=ws_bot_id,
        msg_id=msg_id,
        unified_msg_origin=umo,
        user_pm=user_pm,
    )


class _FakeBot:
    def __init__(self) -> None:
        self.messages: list[Any] = []

    async def send(self, payload: Any) -> None:
        self.messages.append(payload)


def _httpx_stub():
    class _DummyAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def aclose(self):
            return None

    return stub_module(
        "httpx",
        AsyncClient=_DummyAsyncClient,
        HTTPError=Exception,
        TimeoutException=TimeoutError,
        ConnectError=ConnectionError,
    )


_MANAGER_MODULES = [
    "CloudGameUID/utils/sender.py",
    "CloudGameUID/cloudgameuid_manager/schedules.py",
    "CloudGameUID/cloudgameuid_manager/bindings.py",
    "CloudGameUID/cloudgameuid_manager/client.py",
    "CloudGameUID/cloudgameuid_manager/pins.py",
    "CloudGameUID/cloudgameuid_manager/user_web.py",
    "CloudGameUID/cloudgameuid_manager/session.py",
    "CloudGameUID/cloudgameuid_manager/admin_api.py",
    "CloudGameUID/cloudgameuid_manager/__init__.py",
]


def _load_manager_stack(tmp: Path, rec_logger: _RecordingLogger | None = None) -> dict:
    stubs = {"httpx": _httpx_stub(), **plugin_paths_stubs(tmp)}
    if rec_logger is not None:
        stubs.update(logger_stubs(rec_logger))
    return load_modules(_MANAGER_MODULES, stubs)


def _load_sender_stack(tmp: Path, rec_logger: _RecordingLogger | None = None) -> dict:
    stubs = {"httpx": _httpx_stub(), **plugin_paths_stubs(tmp)}
    if rec_logger is not None:
        stubs.update(logger_stubs(rec_logger))
    return load_modules(
        ["CloudGameUID/compat/subscribe.py", "CloudGameUID/utils/sender.py"],
        stubs,
    )


class AutoDailySubscribeNotifyTests(unittest.IsolatedAsyncioTestCase):
    async def test_dm_reenable_preserves_group_and_refreshes_fields_without_wiping_ws_bot_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = _load_manager_stack(Path(tmp))
            mgr = loaded["CloudGameUID/cloudgameuid_manager/__init__.py"]
            sub_mod = loaded["CloudGameUID.compat.subscribe"]
            sub_store = sub_mod.gs_subscribe
            sub_store.clear()

            mgr._BINDING_STORE.bind_account("okww", "10001", "账号1", "okww_10001_账号1", session_valid=True)

            # 1. Enable auto-daily in Group 88888 -> a group Subscribe row is stored with the event fields
            bot_group = _FakeBot()
            ev_group = _make_event(
                user_id="10001",
                user_type="group",
                group_id="88888",
                ws_bot_id="ws_old",
                bot_self_id="bot_self_1",
                msg_id="msg_g1",
                umo="aiocqhttp:GroupMessage:88888",
            )
            await mgr.handle_game_command(bot_group, ev_group, "okww", "auto_daily_on", "账号1")
            self.assertEqual(len(sub_store.rows), 1)
            row = sub_store.rows[0]
            self.assertEqual(row.user_type, "group")
            self.assertEqual(row.group_id, "88888")
            self.assertEqual(row.user_id, "10001")
            self.assertEqual(row.uid, "okww_10001_账号1")
            self.assertEqual(row.bot_id, "onebot")
            self.assertEqual(row.WS_BOT_ID, "ws_old")
            self.assertEqual(row.bot_self_id, "bot_self_1")
            self.assertEqual(row.msg_id, "msg_g1")
            self.assertEqual(row.extra_message, "okww:账号1")
            self.assertEqual(row.umo, "aiocqhttp:GroupMessage:88888")
            self.assertIn("推送位置：当前群聊", bot_group.messages[0])

            # 2. Re-enable in DM with refreshed WS_BOT_ID and msg_id -> must preserve group_id & user_type
            bot_dm = _FakeBot()
            ev_dm = _make_event(
                user_id="10001",
                user_type="direct",
                group_id=None,
                ws_bot_id="ws_new",
                bot_self_id="bot_self_2",
                msg_id="msg_d2",
            )
            await mgr.handle_game_command(bot_dm, ev_dm, "okww", "auto_daily_on", "账号1")
            self.assertEqual(len(sub_store.rows), 1)
            row = sub_store.rows[0]
            self.assertEqual(row.user_type, "group")
            self.assertEqual(row.group_id, "88888")
            self.assertEqual(row.WS_BOT_ID, "ws_new")
            self.assertEqual(row.bot_self_id, "bot_self_2")
            self.assertEqual(row.msg_id, "msg_d2")
            self.assertEqual(row.extra_message, "okww:账号1")
            self.assertIn("推送位置：沿用原群聊", bot_dm.messages[0])

            # 3. Re-enable again in DM with empty/None WS_BOT_ID & bot_self_id -> must NOT wipe them
            bot_dm_empty = _FakeBot()
            ev_dm_empty = _make_event(
                user_id="10001",
                user_type="direct",
                group_id="",
                ws_bot_id=None,
                bot_self_id="",
                msg_id="",
            )
            await mgr.handle_game_command(bot_dm_empty, ev_dm_empty, "okww", "auto_daily_on", "账号1")
            row = sub_store.rows[0]
            self.assertEqual(row.user_type, "group")
            self.assertEqual(row.group_id, "88888")
            self.assertEqual(row.WS_BOT_ID, "ws_new")
            self.assertEqual(row.bot_self_id, "bot_self_2")
            self.assertEqual(row.msg_id, "msg_d2")
            self.assertIn("推送位置：沿用原群聊", bot_dm_empty.messages[0])

            # 4. First-time enable in DM for another account -> direct push target
            mgr._BINDING_STORE.bind_account("okef", "20002", "终末地1", "okef_20002_终末地1", session_valid=True)
            bot_dm_new = _FakeBot()
            ev_dm_new = _make_event(user_id="20002", user_type="direct", group_id=None, ws_bot_id="ws_new")
            await mgr.handle_game_command(bot_dm_new, ev_dm_new, "okef", "auto_daily_on", "终末地1")
            self.assertIn("推送位置：私聊", bot_dm_new.messages[0])
            self.assertEqual(len(sub_store.rows), 2)
            new_row = sub_store.rows[-1]
            self.assertEqual(new_row.user_type, "direct")
            self.assertFalse(new_row.group_id)
            self.assertEqual(new_row.user_id, "20002")

    async def test_group_reenable_moves_group_and_deduplicates_stale_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = _load_manager_stack(Path(tmp))
            mgr = loaded["CloudGameUID/cloudgameuid_manager/__init__.py"]
            sub_mod = loaded["CloudGameUID.compat.subscribe"]
            sub_store = sub_mod.gs_subscribe
            sub_store.clear()

            mgr._BINDING_STORE.bind_account("okww", "10001", "账号1", "okww_10001_账号1", session_valid=True)
            sub_name = mgr._auto_daily_sub_name("okww", "okww_10001_账号1")

            # Seed two duplicate rows with different WS_BOT_IDs
            sub_store.rows.extend(
                [
                    sub_mod.SubscribeRow(
                        id=1,
                        user_id="10001",
                        task_name=sub_name,
                        uid="okww_10001_账号1",
                        user_type="group",
                        group_id="11111",
                        WS_BOT_ID="ws_dead",
                        bot_self_id="bot1",
                        extra_message="okww:账号1",
                    ),
                    sub_mod.SubscribeRow(
                        id=2,
                        user_id="10001",
                        task_name=sub_name,
                        uid="okww_10001_账号1",
                        user_type="group",
                        group_id="11111",
                        WS_BOT_ID="ws_live",
                        bot_self_id="bot1",
                        extra_message="okww:账号1",
                    ),
                ]
            )

            bot_g2 = _FakeBot()
            ev_g2 = _make_event(
                user_id="10001",
                user_type="group",
                group_id="22222",
                ws_bot_id="ws_live",
                bot_self_id="bot1",
                msg_id="msg_g2",
            )
            await mgr.handle_game_command(bot_g2, ev_g2, "okww", "auto_daily_on", "账号1")

            self.assertEqual(len(sub_store.rows), 1)
            row = sub_store.rows[0]
            self.assertEqual(row.id, 2)
            self.assertEqual(row.group_id, "22222")
            self.assertEqual(row.user_type, "group")
            self.assertEqual(row.WS_BOT_ID, "ws_live")
            self.assertEqual(row.msg_id, "msg_g2")
            self.assertIn("推送位置：当前群聊", bot_g2.messages[0])

            # Re-enable in same group with empty WS_BOT_ID -> preserves ws_live
            ev_g2_empty_ws = _make_event(
                user_id="10001",
                user_type="group",
                group_id="22222",
                ws_bot_id="",
                bot_self_id="",
                msg_id="msg_g3",
            )
            await mgr.handle_game_command(_FakeBot(), ev_g2_empty_ws, "okww", "auto_daily_on", "账号1")
            self.assertEqual(len(sub_store.rows), 1)
            row = sub_store.rows[0]
            self.assertEqual(row.WS_BOT_ID, "ws_live")
            self.assertEqual(row.bot_self_id, "bot1")
            self.assertEqual(row.msg_id, "msg_g3")

    async def test_relogin_tag_rotation_migrates_subscription_and_legacy_fallback_resolves(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec_logger = _RecordingLogger()
            loaded = _load_manager_stack(Path(tmp), rec_logger)
            mgr = loaded["CloudGameUID/cloudgameuid_manager/__init__.py"]
            session_mod = loaded["CloudGameUID/cloudgameuid_manager/session.py"]
            sub_mod = loaded["CloudGameUID.compat.subscribe"]
            sub_store = sub_mod.gs_subscribe
            sub_store.clear()

            # Bind initial account & enable auto-daily in Group 88888
            acc1 = mgr._BINDING_STORE.bind_account("okww", "10001", "账号1", "okww_10001_账号1", session_valid=True)
            mgr._BINDING_STORE.set_auto_daily("okww", "10001", "账号1", enabled=True)
            await mgr._register_auto_daily_subscribe(
                _make_event(
                    user_id="10001",
                    user_type="group",
                    group_id="88888",
                    ws_bot_id="ws_live",
                    umo="aiocqhttp:GroupMessage:88888",
                ),
                "okww",
                acc1,
            )
            self.assertEqual(len(sub_store.rows), 1)

            # Rotate tag via relogin allocation (okww_10001_账号1 -> okww_10001_账号1_1)
            alias, rotated_tag = mgr._BINDING_STORE.allocate_alias_and_tag(
                "okww", "10001", "账号1", force_new_tag=True
            )
            self.assertEqual(alias, "账号1")
            self.assertNotEqual(rotated_tag, acc1.account_tag)

            class _FakeClient:
                async def complete_login_session(self, *_a, **_kw):
                    return {"ok": True}

            sent_login: list[Any] = []

            async def _fake_send(payload: Any):
                sent_login.append(payload)

            login_sess = mgr.CGM_LOGIN_STORE.create(
                game_id="okww",
                game_label="鸣潮 OK-WW",
                user_id="10001",
                alias=alias,
                account_tag=rotated_tag,
                cgm_task_id="task-relogin-1",
                client=_FakeClient(),
                login_modes=["phone_sms"],
                ttl_seconds=300,
                source_is_group=False,
                require_chat_confirm=False,
                initial_logged_in=False,
            )
            tracked = session_mod.TrackedCGMTask(
                cgm_task_id="task-relogin-1",
                game_id="okww",
                game_label="鸣潮 OK-WW",
                kind="login_session",
                user_id="10001",
                alias=alias,
                account_tag=rotated_tag,
                send=_fake_send,
                cmd_prefix="okww",
                login_token=login_sess.token,
            )

            await mgr._SESSION_MANAGER._finalize_login_success(_FakeClient(), tracked, login_sess)

            # Subscription must have been migrated to rotated_tag while keeping group_id & user_type!
            self.assertEqual(len(sub_store.rows), 1)
            row = sub_store.rows[0]
            self.assertEqual(row.uid, rotated_tag)
            self.assertEqual(row.task_name, mgr._auto_daily_sub_name("okww", rotated_tag))
            self.assertEqual(row.group_id, "88888")
            self.assertEqual(row.user_type, "group")
            self.assertEqual(row.umo, "aiocqhttp:GroupMessage:88888")

            # Also verify confirm_group_login rotates tag and migrates subscription
            alias_c, rotated_tag_2 = mgr._BINDING_STORE.allocate_alias_and_tag(
                "okww", "10001", "账号1", force_new_tag=True
            )
            self.assertNotEqual(rotated_tag_2, rotated_tag)
            confirm_sess = mgr.CGM_LOGIN_STORE.create(
                game_id="okww",
                game_label="鸣潮 OK-WW",
                user_id="10001",
                alias=alias_c,
                account_tag=rotated_tag_2,
                cgm_task_id="task-relogin-2",
                client=_FakeClient(),
                login_modes=["phone_sms"],
                ttl_seconds=300,
                source_is_group=True,
                require_chat_confirm=True,
                initial_logged_in=False,
            )
            confirm_code = mgr.CGM_LOGIN_STORE.mark_pending_chat_confirm(confirm_sess.token)
            assert confirm_code is not None
            confirm_reply = await mgr._SESSION_MANAGER.confirm_group_login("10001", confirm_code)
            self.assertIn("群聊二次确认通过", confirm_reply)
            self.assertEqual(len(sub_store.rows), 1)
            row = sub_store.rows[0]
            self.assertEqual(row.uid, rotated_tag_2)
            self.assertEqual(row.task_name, mgr._auto_daily_sub_name("okww", rotated_tag_2))
            self.assertEqual(row.group_id, "88888")

            # Resolving auto-daily sender for the rotated account succeeds immediately
            bound_after = mgr._BINDING_STORE.resolve_account("okww", "10001", "账号1")
            assert bound_after is not None
            self.assertEqual(bound_after.account_tag, rotated_tag_2)
            sender = await mgr._resolve_auto_daily_sender("okww", "10001", bound_after)
            self.assertIsNotNone(sender)
            assert sender is not None
            self.assertTrue(sender.is_group)
            self.assertEqual(sender.group_id, "88888")

            # Legacy already-rotated account (e.g. okef_10001_账号1_6) where DB still only has okef_10001_账号1
            sub_store.rows.append(
                sub_mod.SubscribeRow(
                    id=10,
                    user_id="10001",
                    task_name=mgr._auto_daily_sub_name("okef", "okef_10001_账号1"),
                    uid="okef_10001_账号1",
                    user_type="group",
                    group_id="77777",
                    WS_BOT_ID="ws_live",
                    extra_message="okef:账号1",
                )
            )
            legacy_acc = mgr._BINDING_STORE.bind_account(
                "okef", "10001", "账号1", "okef_10001_账号1_6", session_valid=True
            )
            fallback_sender = await mgr._resolve_auto_daily_sender("okef", "10001", legacy_acc)
            self.assertIsNotNone(fallback_sender)
            assert fallback_sender is not None
            self.assertTrue(fallback_sender.is_group)
            self.assertEqual(fallback_sender.group_id, "77777")

            # Missing subscription logs a clear warning instead of failing silently
            missing_acc = mgr._BINDING_STORE.bind_account(
                "bgi", "30003", "无订阅", "bgi_30003_无订阅", session_valid=True
            )
            rec_logger.warnings.clear()
            none_sender = await mgr._resolve_auto_daily_sender("bgi", "30003", missing_acc)
            self.assertIsNone(none_sender)
            self.assertTrue(any("未找到自动每日推送订阅记录" in w for w in rec_logger.warnings))

    async def test_resolve_auto_daily_sender_prefers_group_and_newest_id(self):
        rec_logger = _RecordingLogger()
        with tempfile.TemporaryDirectory() as tmp:
            loaded = _load_sender_stack(Path(tmp), rec_logger)
            sender_mod = loaded["CloudGameUID/utils/sender.py"]
            sub_mod = loaded["CloudGameUID.compat.subscribe"]
            sub_store = sub_mod.gs_subscribe
            sub_store.clear()

            sub_name = "[云游戏CGM自动每日][okww]okww_10001_账号1"
            sub_store.rows.extend(
                [
                    # Oldest row is a group row in a different group
                    sub_mod.SubscribeRow(
                        id=1,
                        user_id="10001",
                        task_name=sub_name,
                        uid="okww_10001_账号1",
                        user_type="group",
                        group_id="10000",
                        bot_id="onebot",
                    ),
                    # A newer direct row must NOT beat a group row
                    sub_mod.SubscribeRow(
                        id=2,
                        user_id="10001",
                        task_name=sub_name,
                        uid="okww_10001_账号1",
                        user_type="direct",
                        group_id=None,
                        bot_id="onebot",
                    ),
                    # Older group row
                    sub_mod.SubscribeRow(
                        id=3,
                        user_id="10001",
                        task_name=sub_name,
                        uid="okww_10001_账号1",
                        user_type="group",
                        group_id="30000",
                        bot_id="onebot",
                    ),
                    # Newest group row wins
                    sub_mod.SubscribeRow(
                        id=9,
                        user_id="10001",
                        task_name=sub_name,
                        uid="okww_10001_账号1",
                        user_type="group",
                        group_id="90000",
                        bot_id="onebot",
                    ),
                ]
            )

            resolved = await sender_mod.resolve_auto_daily_subscribe_sender(
                sub_name=sub_name,
                uid="okww_10001_账号1",
                user_id="10001",
                game_task_prefix="[云游戏CGM自动每日][okww]",
                gs_subscribe=sub_store,
                subscribe_model=sub_mod.Subscribe,
                logger_tag="CloudGameManager/okww",
            )
            self.assertIsNotNone(resolved)
            assert resolved is not None
            self.assertTrue(resolved.is_group)
            self.assertEqual(resolved.group_id, "90000")
            self.assertEqual(resolved.user_id, "10001")
            self.assertEqual(resolved.bot_id, "onebot")

    async def test_make_subscribe_sender_wraps_compat_row_and_propagates_send_result(self):
        rec_logger = _RecordingLogger()
        with tempfile.TemporaryDirectory() as tmp:
            loaded = _load_sender_stack(Path(tmp), rec_logger)
            sender_mod = loaded["CloudGameUID/utils/sender.py"]
            sub_mod = loaded["CloudGameUID.compat.subscribe"]

            sent: list[tuple[str, Any]] = []

            async def hook(umo: str, payload: Any) -> int:
                sent.append((umo, payload))
                return 0

            sub_mod.bind_send_hook(hook)
            try:
                group_row = sub_mod.SubscribeRow(
                    id=1,
                    user_id="10001",
                    bot_id="onebot",
                    bot_self_id="999000",
                    WS_BOT_ID="ws_live",
                    user_type="group",
                    group_id="88888",
                    umo="aiocqhttp:GroupMessage:88888",
                )
                sender = sender_mod.make_subscribe_sender(group_row, logger_tag="CloudGameManager/okww")
                self.assertTrue(sender.is_group)
                self.assertEqual(sender.group_id, "88888")
                self.assertEqual(sender.user_id, "10001")
                self.assertEqual(sender.bot_id, "onebot")

                res = await sender("▶️ 任务开始")
                self.assertEqual(res, 0)
                self.assertEqual(sent, [("aiocqhttp:GroupMessage:88888", "▶️ 任务开始")])

                direct_row = sub_mod.SubscribeRow(
                    id=2,
                    user_id="20002",
                    bot_id="onebot",
                    user_type="direct",
                    group_id="",
                    umo="aiocqhttp:FriendMessage:20002",
                )
                sender_direct = sender_mod.make_subscribe_sender(
                    direct_row, logger_tag="CloudGameManager/okef"
                )
                self.assertFalse(sender_direct.is_group)
                self.assertIsNone(sender_direct.group_id)
                await sender_direct("✅ 任务完成")
                self.assertEqual(sent[-1], ("aiocqhttp:FriendMessage:20002", "✅ 任务完成"))
            finally:
                sub_mod.bind_send_hook(None)

            # Send failures are logged and re-raised (no silent active-bot fallback anymore)
            class _BrokenRow:
                async def send(self, payload: Any) -> Any:
                    raise RuntimeError("ws closed")

            sender_broken = sender_mod.make_subscribe_sender(_BrokenRow(), logger_tag="CloudGameManager/okef")
            with self.assertRaises(RuntimeError):
                await sender_broken("x")
            self.assertTrue(any("自动每日订阅推送失败" in w for w in rec_logger.warnings))

    async def test_okww_session_tag_rotation_and_sra_dm_preserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec_logger = _RecordingLogger()
            stubs = {"httpx": _httpx_stub(), **plugin_paths_stubs(Path(tmp)), **logger_stubs(rec_logger)}
            loaded = load_modules(
                [
                    "CloudGameUID/compat/subscribe.py",
                    "CloudGameUID/utils/sender.py",
                    "CloudGameUID/cloudgameuid_core/coordinator.py",
                    "CloudGameUID/cloudgameuid_okww/bindings.py",
                    "CloudGameUID/cloudgameuid_okww/client.py",
                    "CloudGameUID/cloudgameuid_okww/login_web.py",
                    "CloudGameUID/cloudgameuid_okww/session.py",
                ],
                stubs,
            )
            sender_mod = loaded["CloudGameUID/utils/sender.py"]
            bindings_mod = loaded["CloudGameUID/cloudgameuid_okww/bindings.py"]
            session_mod = loaded["CloudGameUID/cloudgameuid_okww/session.py"]
            sub_mod = loaded["CloudGameUID.compat.subscribe"]
            sub_store = sub_mod.gs_subscribe
            sub_store.clear()

            okww_bindings = bindings_mod.OKWWBindingStore(Path(tmp) / "okww_bindings.json")
            acc = okww_bindings.bind_account("50001", "大号", "okww_50001_大号", session_valid=True)
            okww_bindings.set_auto_daily("50001", "大号", enabled=True)

            old_sub = f"[云游戏OKWW自动每日]{acc.account_tag}"
            await sender_mod.upsert_auto_daily_subscribe(
                _make_event(user_id="50001", user_type="group", group_id="66666", ws_bot_id="ws_1"),
                sub_name=old_sub,
                uid=acc.account_tag,
                extra_message=acc.alias,
                gs_subscribe=sub_store,
                subscribe_model=sub_mod.Subscribe,
                logger_tag="OK-WW",
            )

            async def _on_rot(_uid: str, old_tag: str, bound_acc: Any) -> bool:
                return await sender_mod.migrate_auto_daily_subscribe(
                    old_sub_name=f"[云游戏OKWW自动每日]{old_tag}",
                    old_uid=old_tag,
                    new_sub_name=f"[云游戏OKWW自动每日]{bound_acc.account_tag}",
                    new_uid=bound_acc.account_tag,
                    extra_message=bound_acc.alias,
                    gs_subscribe=sub_store,
                    subscribe_model=sub_mod.Subscribe,
                    logger_tag="OK-WW",
                )

            okww_mgr = session_mod.OKWWSessionManager(
                okww_bindings,
                on_account_tag_rotated=_on_rot,
            )

            class _FakeOKWWClient:
                async def stop_backend(self):
                    return None

            alias, new_tag = okww_bindings.allocate_alias_and_tag("50001", "大号", force_new_tag=True)
            self.assertNotEqual(new_tag, acc.account_tag)

            sent: list[Any] = []

            async def _send(payload: Any):
                sent.append(payload)

            sess = session_mod.OKWWActiveSession(
                session_type="web_login",
                user_id="50001",
                alias=alias,
                account_tag=new_tag,
                send=_send,
                cmd_prefix="okww",
            )
            await okww_mgr._finish_web_login_success(sess, _FakeOKWWClient())

            self.assertEqual(len(sub_store.rows), 1)
            row = sub_store.rows[0]
            self.assertEqual(row.uid, new_tag)
            self.assertEqual(row.task_name, f"[云游戏OKWW自动每日]{new_tag}")
            self.assertEqual(row.group_id, "66666")
            self.assertEqual(row.user_type, "group")

            # Verify SRA-style upsert also preserves group on DM re-enable
            sra_target_1 = await sender_mod.upsert_auto_daily_subscribe(
                _make_event(user_id="60001", user_type="group", group_id="55555", ws_bot_id="ws_1"),
                sub_name="[云游戏SRA自动每日]sra_60001_主号",
                uid="sra_60001_主号",
                extra_message="主号",
                gs_subscribe=sub_store,
                subscribe_model=sub_mod.Subscribe,
                logger_tag="SRA",
            )
            self.assertEqual(sra_target_1, "当前群聊")
            sra_target_2 = await sender_mod.upsert_auto_daily_subscribe(
                _make_event(user_id="60001", user_type="direct", group_id=None, ws_bot_id="ws_2"),
                sub_name="[云游戏SRA自动每日]sra_60001_主号",
                uid="sra_60001_主号",
                extra_message="主号",
                gs_subscribe=sub_store,
                subscribe_model=sub_mod.Subscribe,
                logger_tag="SRA",
            )
            self.assertEqual(sra_target_2, "沿用原群聊")
            sra_rows = await sub_store.get_subscribe(
                "[云游戏SRA自动每日]sra_60001_主号", uid="sra_60001_主号"
            )
            self.assertEqual(len(sra_rows), 1)
            self.assertEqual(sra_rows[0].user_type, "group")
            self.assertEqual(sra_rows[0].group_id, "55555")
            self.assertEqual(sra_rows[0].WS_BOT_ID, "ws_2")


if __name__ == "__main__":
    unittest.main()
