from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import suppress
import re
from typing import Any

from ..compat.logger import logger

try:
    from ..compat.segment import MessageSegment
except ImportError:  # pragma: no cover
    MessageSegment = None  # type: ignore[assignment]

SendFunc = Callable[[Any], Awaitable[Any]]

_INVALID_CHARS_RE = re.compile(r'[\\/:*?"<>|\s]+')


def is_bot_owner(user_pm: int | None) -> bool:
    return isinstance(user_pm, int) and user_pm <= 1


def mask_user_id(user_id: str) -> str:
    """Mask a user ID for non-owner public display (e.g. 123456789 -> 12***89)."""
    raw = str(user_id or "").strip()
    if len(raw) <= 4:
        return "***"
    if len(raw) <= 6:
        return f"{raw[0]}***{raw[-1]}"
    return f"{raw[:2]}***{raw[-2:]}"


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}小时{minutes}分{secs}秒"
    if minutes:
        return f"{minutes}分{secs}秒"
    return f"{secs}秒"


def sanitize_token(value: str, fallback: str = "user", max_len: int = 32) -> str:
    cleaned = _INVALID_CHARS_RE.sub("_", value.strip()).strip("_.")
    return cleaned[:max_len] or fallback


def build_command_regex(
    triggers: Sequence[str],
    subcommands: Sequence[str],
    *,
    allow_bare_triggers: Sequence[str] = (),
    exclude_subcommands: Sequence[str] = (),
) -> str:
    """Compile a narrow, anchored regex matching only configured trigger + subcommand combinations.

    Never matches arbitrary chat text (avoiding global `^[\\s\\S]+$` traps that block AI Core).
    If `exclude_subcommands` is provided, negative lookaheads prevent shorter prefixes in
    `subcommands` from shadowing longer subcommands belonging to another SV.
    """
    clean_triggers = list(dict.fromkeys(t.strip() for t in triggers if t and t.strip()))
    bare_set = {t.strip().lower() for t in allow_bare_triggers if t and t.strip()}
    excluded = [e.strip() for e in exclude_subcommands if e and e.strip()]

    sub_list = sorted(
        {s.strip() for s in subcommands if s and s.strip()},
        key=len,
        reverse=True,
    )
    ascii_subs = [s for s in sub_list if s.isascii()]
    non_ascii_subs = [s for s in sub_list if not s.isascii()]

    def _sub_pattern(items: list[str]) -> str:
        parts: list[str] = []
        for item in items:
            escaped = re.escape(item)
            low_item = item.lower()
            block_suffixes = sorted(
                {
                    e[len(item) :]
                    for e in excluded
                    if len(e) > len(item) and e.lower().startswith(low_item)
                },
                key=len,
                reverse=True,
            )
            neg_lookahead = (
                f"(?!{'|'.join(re.escape(suf) for suf in block_suffixes)})"
                if block_suffixes
                else ""
            )
            if item.isascii():
                parts.append(f"{escaped}{neg_lookahead}(?![A-Za-z0-9])")
            else:
                parts.append(f"{escaped}{neg_lookahead}")
        return "|".join(parts)

    all_sub_pat = _sub_pattern(sub_list)
    non_ascii_pat = _sub_pattern(non_ascii_subs)
    ascii_pat = _sub_pattern(ascii_subs)

    branches: list[str] = []
    for trig in clean_triggers:
        esc_trig = re.escape(trig)
        allow_bare = trig.lower() in bare_set
        sub_branches: list[str] = []
        if allow_bare:
            sub_branches.append(r"\s*")
        if trig.isascii():
            # ASCII trigger: require whitespace before ASCII subcommands, allow spaceless Chinese subcommands
            if non_ascii_pat:
                sub_branches.append(rf"\s*(?:{non_ascii_pat})[\s\S]*")
            if ascii_pat:
                sub_branches.append(rf"\s+(?:{ascii_pat})[\s\S]*")
        elif all_sub_pat:
            sub_branches.append(rf"\s*(?:{all_sub_pat})[\s\S]*")

        if sub_branches:
            branches.append(f"(?:{esc_trig}(?:{'|'.join(sub_branches)}))")

    if not branches:
        return r"(?!)"
    return rf"(?i)^\s*(?P<raw>(?:{'|'.join(branches)}))$"


class SessionSender:
    """Callable async sender carrying target metadata for @mention & fallback push."""

    def __init__(
        self,
        func: SendFunc,
        *,
        user_id: str = "",
        is_group: bool = False,
        bot_id: str = "",
        group_id: str | None = None,
    ) -> None:
        self._func = func
        self.user_id = str(user_id)
        self.is_group = bool(is_group)
        self.bot_id = str(bot_id)
        self.group_id = group_id

    async def __call__(self, payload: Any) -> Any:
        return await self._func(payload)


def build_at_payload(user_id: str, text: str, *, include_at: bool = True) -> Any:
    """Prefix text with MessageSegment.at(user_id) when in group chat."""
    uid = str(user_id or "").strip()
    if not include_at or not uid:
        return text
    if MessageSegment is not None:
        return [MessageSegment.at(uid), MessageSegment.text(f"\n{text}")]
    return f"@{uid}\n{text}"


async def safe_send(
    send: SendFunc | None,
    payload: Any,
    *,
    logger_tag: str = "CloudGame",
) -> None:
    if send is None:
        return
    try:
        await send(payload)
    except Exception as exc:
        logger.warning(f"[{logger_tag}] 主动推送消息失败: {exc}")


async def send_at_user(
    send: SendFunc | None,
    user_id: str,
    text: str,
    *,
    logger_tag: str = "CloudGame",
    force_at: bool | None = None,
) -> None:
    """Send text notification and @mention the user in group chats."""
    if send is None:
        return
    if force_at is not None:
        include_at = force_at
    else:
        include_at = bool(getattr(send, "is_group", True))
    payload = build_at_payload(user_id, text, include_at=include_at)
    await safe_send(send, payload, logger_tag=logger_tag)



def make_session_sender(bot: Any, ev: Any, *, logger_tag: str = "CloudGame") -> SessionSender:
    """绑定当前会话的 AstrBot 主动发送器，供后台任务/网页回调推送使用。"""
    user_type = str(getattr(ev, "user_type", "direct") or "direct")
    raw_group_id = getattr(ev, "group_id", None)
    group_id = str(raw_group_id).strip() if raw_group_id else None
    is_group = user_type == "group" or bool(group_id)
    user_id = str(getattr(ev, "user_id", "") or "").strip()

    async def _send(payload: Any) -> Any:
        send = getattr(bot, "send_background", None)
        if send is None:
            send = bot.send
        return await send(payload)

    return SessionSender(
        _send,
        user_id=user_id,
        is_group=is_group,
        bot_id=str(getattr(ev, "bot_id", "") or ""),
        group_id=group_id,
    )

def _clean_opt_str(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return ""
    return str(value).strip()



def _is_valid_group_sub(row: Any) -> bool:
    user_type = _clean_opt_str(getattr(row, "user_type", None)).lower()
    group_id = _clean_opt_str(getattr(row, "group_id", None))
    return user_type != "direct" and bool(group_id)



def select_best_subscribe_row(
    rows: Sequence[Any],
    *,
    active_bots: Mapping[str, Any] | None = None,
    preferred_alias: str = "",
) -> Any | None:
    """Pick the best Subscribe row: matching alias > group > newest id."""
    if not rows:
        return None
    alias_clean = preferred_alias.strip().lower()

    def _score(item: tuple[int, Any]) -> tuple[int, int, int, int]:
        idx, row = item
        alias_score = 0
        if alias_clean:
            extra_msg = _clean_opt_str(getattr(row, "extra_message", None)).lower()
            if extra_msg == alias_clean or extra_msg.endswith(f":{alias_clean}"):
                alias_score = 1
        group_score = 1 if _is_valid_group_sub(row) else 0
        raw_id = getattr(row, "id", None)
        row_id = raw_id if isinstance(raw_id, int) and not isinstance(raw_id, bool) else -1
        return (alias_score, group_score, row_id, idx)

    return max(enumerate(rows), key=_score)[1]

async def _deduplicate_subscribe_rows(
    existing: Sequence[Any],
    keeper: Any,
    *,
    sub_name: str,
    uid: str,
    subscribe_model: Any,
    logger_tag: str,
) -> bool:
    """Delete stale duplicate Subscribe rows for (sub_name, uid), keeping `keeper`."""
    if len(existing) <= 1:
        return True
    delete_row = getattr(subscribe_model, "delete_row", None)
    if not callable(delete_row):
        return False

    keeper_id = getattr(keeper, "id", None)
    all_have_distinct_ids = isinstance(keeper_id, int) and not isinstance(keeper_id, bool)
    seen_ids = {keeper_id} if all_have_distinct_ids else set()
    dup_ids: list[int] = []
    for row in existing:
        if row is keeper:
            continue
        rid = getattr(row, "id", None)
        if isinstance(rid, int) and not isinstance(rid, bool) and rid not in seen_ids:
            seen_ids.add(rid)
            dup_ids.append(rid)
        else:
            all_have_distinct_ids = False

    if all_have_distinct_ids and dup_ids:
        deleted_count = 0
        for rid in dup_ids:
            with suppress(Exception):
                await delete_row(id=rid)
                deleted_count += 1
        if deleted_count > 0:
            logger.info(
                f"[{logger_tag}] 已清理 {deleted_count} 条重复的自动每日推送订阅({sub_name}, 保留 id={keeper_id})"
            )
        return deleted_count == len(dup_ids)

    keeper_ws = getattr(keeper, "WS_BOT_ID", None)
    deleted_any = False
    for row in existing:
        if row is keeper:
            continue
        row_ws = getattr(row, "WS_BOT_ID", None)
        if row_ws != keeper_ws:
            with suppress(Exception):
                await delete_row(task_name=sub_name, uid=uid, WS_BOT_ID=row_ws)
                deleted_any = True
    return deleted_any



async def upsert_auto_daily_subscribe(
    ev: Any,
    *,
    sub_name: str,
    uid: str,
    extra_message: str,
    gs_subscribe: Any,
    subscribe_model: Any,
    logger_tag: str = "CloudGame",
) -> str:
    """Create or safely update an auto-daily Subscribe record.

    Returns the resolved push target label: ``当前群聊`` / ``沿用原群聊`` / ``私聊``。
    """
    ev_user_id = _clean_opt_str(getattr(ev, "user_id", None))
    ev_bot_id = _clean_opt_str(getattr(ev, "bot_id", None))
    ev_bot_self_id = _clean_opt_str(getattr(ev, "bot_self_id", None))
    ev_ws_bot_id = _clean_opt_str(getattr(ev, "WS_BOT_ID", None))
    ev_msg_id = _clean_opt_str(getattr(ev, "msg_id", None))
    ev_user_type = _clean_opt_str(getattr(ev, "user_type", None))
    ev_group_id = _clean_opt_str(getattr(ev, "group_id", None))
    ev_umo = _clean_opt_str(getattr(ev, "unified_msg_origin", None))
    ev_is_group = (
        ev_user_type.lower() != "direct"
        and (ev_user_type.lower() in ("group", "channel", "sub_channel") or bool(ev_group_id))
        and bool(ev_group_id)
    )
    fallback_label = "当前群聊" if ev_is_group else "私聊"

    try:
        existing_raw = await gs_subscribe.get_subscribe(sub_name, uid=uid)
        existing = list(existing_raw) if existing_raw else []
        if not existing:
            await gs_subscribe.add_subscribe(
                "single",
                sub_name,
                ev,
                extra_message=extra_message,
                uid=uid,
            )
            return fallback_label

        best_existing = select_best_subscribe_row(existing)
        assert best_existing is not None

        if ev_is_group:
            keeper = best_existing
            target_user_type = (
                ev_user_type
                if ev_user_type.lower() in ("group", "channel", "sub_channel")
                else "group"
            )
            target_group_id: str | None = ev_group_id
            target_umo = ev_umo or _clean_opt_str(getattr(keeper, "umo", None))
            push_target = "当前群聊"
        else:
            group_rows = [row for row in existing if _is_valid_group_sub(row)]
            preserved_group = (
                select_best_subscribe_row(group_rows) if group_rows else None
            )
            if preserved_group is not None:
                keeper = preserved_group
                target_user_type = _clean_opt_str(getattr(preserved_group, "user_type", None)) or "group"
                target_group_id = _clean_opt_str(getattr(preserved_group, "group_id", None))
                target_umo = _clean_opt_str(getattr(preserved_group, "umo", None)) or ev_umo
                push_target = "沿用原群聊"
            else:
                keeper = best_existing
                target_user_type = "direct"
                target_group_id = ""
                target_umo = ev_umo or _clean_opt_str(getattr(keeper, "umo", None))
                push_target = "私聊"

        resolved_user_id = ev_user_id or _clean_opt_str(getattr(keeper, "user_id", None))
        resolved_bot_id = ev_bot_id or _clean_opt_str(getattr(keeper, "bot_id", None))
        resolved_bot_self_id = ev_bot_self_id or _clean_opt_str(getattr(keeper, "bot_self_id", None))
        resolved_msg_id = ev_msg_id or _clean_opt_str(getattr(keeper, "msg_id", None))

        update_data: dict[str, Any] = {
            "user_type": target_user_type,
            "group_id": target_group_id,
            "extra_message": extra_message,
            "umo": target_umo,
        }
        if resolved_user_id:
            update_data["user_id"] = resolved_user_id
        if resolved_bot_id:
            update_data["bot_id"] = resolved_bot_id
        if resolved_bot_self_id:
            update_data["bot_self_id"] = resolved_bot_self_id
        if ev_ws_bot_id:
            update_data["WS_BOT_ID"] = ev_ws_bot_id
        if resolved_msg_id:
            update_data["msg_id"] = resolved_msg_id

        deduped = await _deduplicate_subscribe_rows(
            existing,
            keeper,
            sub_name=sub_name,
            uid=uid,
            subscribe_model=subscribe_model,
            logger_tag=logger_tag,
        )

        keeper_id = getattr(keeper, "id", None)
        if len(existing) > 1 and not deduped and isinstance(keeper_id, int) and not isinstance(keeper_id, bool):
            select_data: dict[str, Any] = {"id": keeper_id}
        else:
            select_data = {"task_name": sub_name, "uid": uid}

        await subscribe_model.update_data_by_data(select_data, update_data)
        return push_target
    except Exception as exc:
        logger.warning(f"[{logger_tag}] 保存自动每日推送订阅失败({uid}): {exc}")
        return fallback_label


async def migrate_auto_daily_subscribe(
    *,
    old_sub_name: str,
    old_uid: str,
    new_sub_name: str,
    new_uid: str,
    extra_message: str,
    gs_subscribe: Any,
    subscribe_model: Any,
    logger_tag: str = "CloudGame",
) -> bool:
    """Migrate an existing auto-daily Subscribe record when account_tag rotates on relogin."""
    if not old_uid or not new_uid or (old_sub_name == new_sub_name and old_uid == new_uid):
        return False
    try:
        old_raw = await gs_subscribe.get_subscribe(old_sub_name, uid=old_uid)
        old_rows = list(old_raw) if old_raw else []
        if not old_rows:
            return False

        new_raw = await gs_subscribe.get_subscribe(new_sub_name, uid=new_uid)
        new_rows = list(new_raw) if new_raw else []
        if new_rows:
            delete_row = getattr(subscribe_model, "delete_row", None)
            if callable(delete_row):
                with suppress(Exception):
                    await delete_row(task_name=old_sub_name, uid=old_uid)
            logger.info(
                f"[{logger_tag}] 目标账号自动每日订阅已存在，已清理旧标签订阅: {old_uid} -> {new_uid}"
            )
            return True

        keeper = select_best_subscribe_row(old_rows)
        assert keeper is not None
        await _deduplicate_subscribe_rows(
            old_rows,
            keeper,
            sub_name=old_sub_name,
            uid=old_uid,
            subscribe_model=subscribe_model,
            logger_tag=logger_tag,
        )

        await subscribe_model.update_data_by_data(
            {"task_name": old_sub_name, "uid": old_uid},
            {
                "task_name": new_sub_name,
                "uid": new_uid,
                "extra_message": extra_message,
            },
        )
        logger.info(f"[{logger_tag}] 已迁移自动每日推送订阅: {old_uid} -> {new_uid}")
        return True
    except Exception as exc:
        logger.warning(f"[{logger_tag}] 迁移自动每日推送订阅失败({old_uid} -> {new_uid}): {exc}")
        return False


async def resolve_auto_daily_subscribe_sender(
    *,
    sub_name: str,
    uid: str,
    user_id: str,
    game_task_prefix: str,
    gs_subscribe: Any,
    subscribe_model: Any,
    logger_tag: str = "CloudGame",
    account_alias: str = "",
) -> SessionSender | None:
    """Resolve the best auto-daily Subscribe sender with same-game fallback."""
    clean_user_id = _clean_opt_str(user_id)
    try:
        subs_raw = await gs_subscribe.get_subscribe(sub_name, uid=uid)
        subs = list(subs_raw) if subs_raw else []
        if subs:
            best = select_best_subscribe_row(subs)
            if best is not None:
                return make_subscribe_sender(best, logger_tag=logger_tag)

        if clean_user_id and game_task_prefix:
            candidate_rows: list[Any] = []
            select_rows = getattr(subscribe_model, "select_rows", None)
            get_all_data = getattr(subscribe_model, "get_all_data", None)
            if callable(select_rows):
                rows = await select_rows(user_id=clean_user_id)
                candidate_rows = list(rows) if rows else []
            elif callable(get_all_data):
                rows = await get_all_data()
                candidate_rows = [
                    r
                    for r in (rows or [])
                    if _clean_opt_str(getattr(r, "user_id", None)) == clean_user_id
                ]

            same_game = [
                r
                for r in candidate_rows
                if _clean_opt_str(getattr(r, "user_id", None)) == clean_user_id
                and _clean_opt_str(getattr(r, "task_name", None)).startswith(game_task_prefix)
            ]
            if same_game:
                best_fallback = select_best_subscribe_row(
                    same_game,
                    preferred_alias=account_alias,
                )
                if best_fallback is not None:
                    logger.info(
                        f"[{logger_tag}] 未找到精确自动每日订阅({uid})，"
                        f"已回退同游戏订阅(user={clean_user_id}, fallback_uid={getattr(best_fallback, 'uid', None)})"
                    )
                    return make_subscribe_sender(best_fallback, logger_tag=logger_tag)

        logger.warning(
            f"[{logger_tag}] 未找到自动每日推送订阅记录(user={clean_user_id or '-'}, uid={uid}, task={sub_name})，"
            f"本次自动每日开始/完成通知将无法推送，请重新发送「开启自动每日」。"
        )
    except Exception as exc:
        logger.warning(f"[{logger_tag}] 读取自动每日推送订阅失败({uid}): {exc}")
    return None


def make_subscribe_sender(sub: Any, *, logger_tag: str = "CloudGame") -> SessionSender:
    """Wrap a compat Subscribe row as a SessionSender (proactive push to its umo)."""
    user_id = _clean_opt_str(getattr(sub, "user_id", None))
    raw_user_type = _clean_opt_str(getattr(sub, "user_type", None)) or "group"
    group_id = _clean_opt_str(getattr(sub, "group_id", None)) or None
    bot_id = _clean_opt_str(getattr(sub, "bot_id", None))

    if raw_user_type.lower() == "direct":
        is_group = False
    elif group_id:
        is_group = True
    else:
        is_group = raw_user_type.lower() == "group"

    async def _send(payload: Any) -> Any:
        try:
            return await sub.send(payload)
        except Exception as exc:
            logger.warning(f"[{logger_tag}] 自动每日订阅推送失败: {exc}")
            raise

    return SessionSender(
        _send,
        user_id=user_id,
        is_group=is_group,
        bot_id=bot_id,
        group_id=group_id if is_group else None,
    )
