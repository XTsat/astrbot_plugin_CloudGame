from __future__ import annotations

import asyncio
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import re
from typing import Any

from ..cloudgameuid_config.cg_config import (
    HELP_THEME_BLUE,
    HELP_THEME_RED,
    get_cg_help_theme,
    get_cg_trigger,
    get_okww_trigger,
    get_sra_trigger,
)
from ..compat.logger import logger
from ..compat.segment import MessageSegment
from ..version import CloudGameUID_version

HELP_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = HELP_DIR.parents[1]
HELP_DATA_PATH = HELP_DIR / "help.json"
LOGO_PATH = PLUGIN_ROOT / "logo.png"


@dataclass(frozen=True)
class HelpThemeSpec:
    key: str
    texture_dir: Path
    icon_dir: Path
    plugin_icon_path: Path
    version_badge_color: tuple[int, int, int]
    banner_title_color: tuple[int, int, int]
    banner_sub_color: tuple[int, int, int]
    cag_title_color: tuple[int, int, int]
    cag_sub_color: tuple[int, int, int]


THEME_SPECS: dict[str, HelpThemeSpec] = {
    HELP_THEME_RED: HelpThemeSpec(
        key=HELP_THEME_RED,
        texture_dir=HELP_DIR / "texture2d",
        icon_dir=HELP_DIR / "icon_path",
        plugin_icon_path=HELP_DIR / "texture2d" / "plugin_icon.png",
        version_badge_color=(196, 34, 50),
        banner_title_color=(246, 242, 240),
        banner_sub_color=(162, 156, 158),
        cag_title_color=(244, 240, 238),
        cag_sub_color=(152, 146, 148),
    ),
    HELP_THEME_BLUE: HelpThemeSpec(
        key=HELP_THEME_BLUE,
        texture_dir=HELP_DIR / "themes" / "blue" / "texture2d",
        icon_dir=HELP_DIR / "themes" / "blue" / "icon_path",
        plugin_icon_path=LOGO_PATH,
        version_badge_color=(22, 168, 148),
        banner_title_color=(246, 250, 255),
        banner_sub_color=(172, 206, 234),
        cag_title_color=(244, 249, 255),
        cag_sub_color=(158, 192, 222),
    ),
}


def normalize_help_theme(theme: str | None) -> str:
    if theme is None:
        return get_cg_help_theme()
    raw = str(theme).strip().lower()
    if raw in {"蓝紫", "blue", "purple", "v1"}:
        return HELP_THEME_BLUE
    return HELP_THEME_RED


def get_theme_spec(theme: str | None = None) -> HelpThemeSpec:
    resolved = normalize_help_theme(theme)
    return THEME_SPECS.get(resolved, THEME_SPECS[HELP_THEME_RED])


def _apply_custom_triggers(
    help_data: dict[str, Any],
    *,
    cg_trigger: str,
    sra_trigger: str,
    okww_trigger: str,
) -> dict[str, Any]:
    if cg_trigger == "cg" and sra_trigger == "sra" and okww_trigger == "okww":
        return help_data

    replacements = [
        (re.compile(r"(?<![A-Za-z0-9_])cg(?=[\u4e00-\u9fff/\[<\s]|$)"), cg_trigger),
        (re.compile(r"(?<![A-Za-z0-9_])sra(?=[\u4e00-\u9fff/\[<\s]|$)"), sra_trigger),
        (re.compile(r"(?<![A-Za-z0-9_])okww(?=[\u4e00-\u9fff/\[<\s]|$)"), okww_trigger),
    ]
    patched: dict[str, Any] = {}
    for cag_name, cag_val in help_data.items():
        new_items = []
        for item in cag_val.get("data", []):
            new_item = dict(item)
            eg = str(new_item.get("eg", ""))
            for pattern, repl in replacements:
                eg = pattern.sub(repl, eg)
            new_item["eg"] = eg
            new_items.append(new_item)
        new_cag = dict(cag_val)
        new_cag["data"] = new_items
        patched[cag_name] = new_cag
    return patched


def get_help_data() -> dict[str, Any]:
    raw = json.loads(HELP_DATA_PATH.read_text(encoding="utf-8"))
    return _apply_custom_triggers(
        raw,
        cg_trigger=get_cg_trigger(),
        sra_trigger=get_sra_trigger(),
        okww_trigger=get_okww_trigger(),
    )


# ── 帮助图渲染（Pillow，本地离屏绘制） ──

_FONT_CACHE: dict[tuple[int, bool], Any] = {}

_FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def _load_font(size: int, bold: bool = False) -> Any:
    key = (size, bold)
    cached = _FONT_CACHE.get(key)
    if cached is not None:
        return cached

    from PIL import ImageFont

    font: Any = None
    try:  # prefer AstrBot's cross-platform CJK font resolver when available
        from astrbot.core.utils.t2i.local_strategy import FontManager

        font = FontManager.get_font(size, bold=bold)
    except Exception:
        font = None

    if font is None:
        for candidate in _FONT_CANDIDATES:
            try:
                if Path(candidate).is_file():
                    font = ImageFont.truetype(candidate, size)
                    break
            except Exception:
                continue
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


def _load_icon(spec: HelpThemeSpec, name: str) -> Any:
    from PIL import Image

    candidate = spec.icon_dir / f"{name}.png"
    if candidate.is_file():
        return Image.open(candidate).convert("RGBA")
    for icon in spec.icon_dir.glob("*.png"):
        if icon.stem and icon.stem in name:
            return Image.open(icon).convert("RGBA")
    fallback = spec.icon_dir / "通用.png"
    if fallback.is_file():
        return Image.open(fallback).convert("RGBA")
    if LOGO_PATH.is_file():
        return Image.open(LOGO_PATH).convert("RGBA")
    return Image.new("RGBA", (72, 72), (90, 90, 90, 255))


def _fit_cover(image: Any, width: int, height: int) -> Any:

    ratio = max(width / image.width, height / image.height)
    resized = image.resize((math.ceil(image.width * ratio), math.ceil(image.height * ratio)))
    left = max(0, (resized.width - width) // 2)
    top = max(0, (resized.height - height) // 2)
    return resized.crop((left, top, left + width, top + height))


def _wrap_text(draw: Any, text: str, font: Any, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for char in text:
        probe = current + char
        if current and draw.textlength(probe, font=font) > max_width:
            lines.append(current)
            current = char
        else:
            current = probe
    if current:
        lines.append(current)
    return lines


def render_help_image(help_data: dict[str, Any], spec: HelpThemeSpec, pm: int = 6) -> bytes:
    """把 help.json 渲染成一张帮助卡片 PNG（返回 PNG 字节）。"""
    from PIL import Image, ImageDraw

    width = 1545
    margin_x = 60
    gap = 24
    columns = 3
    banner_h = 300
    header_h = 108
    item_h = 150
    footer_h = 130

    visible: list[tuple[str, dict[str, Any]]] = []
    for cag_name, cag_val in help_data.items():
        required_pm = int(cag_val.get("pm", 6) or 6)
        if int(pm) > required_pm:
            continue
        visible.append((cag_name, cag_val))

    col_w = (width - margin_x * 2 - gap * (columns - 1)) // columns

    layout: list[tuple[str, dict[str, Any], int, int]] = []  # name, cag, rows, block_height
    total_h = banner_h + 20
    for name, cag in visible:
        rows = max(1, math.ceil(len(cag.get("data", [])) / columns))
        block = header_h + 16 + rows * item_h + gap * (rows - 1) + gap
        layout.append((name, cag, rows, block))
        total_h += block
    total_h += footer_h

    canvas = Image.new("RGBA", (width, total_h), (16, 16, 20, 255))
    bg_path = spec.texture_dir / "bg.jpg"
    if bg_path.is_file():
        canvas.paste(_fit_cover(Image.open(bg_path).convert("RGBA"), width, total_h), (0, 0))

    draw = ImageDraw.Draw(canvas)
    title_font = _load_font(64, bold=True)
    sub_font = _load_font(28)
    badge_font = _load_font(26, bold=True)
    cag_font = _load_font(40, bold=True)
    cag_desc_font = _load_font(24)
    item_font = _load_font(30, bold=True)
    eg_font = _load_font(23)
    small_font = _load_font(20)

    # ── Banner ──
    banner_path = spec.texture_dir / "banner_bg.jpg"
    if banner_path.is_file():
        banner = _fit_cover(Image.open(banner_path).convert("RGBA"), width, banner_h)
        canvas.paste(banner, (0, 0))

    icon_path = spec.plugin_icon_path if spec.plugin_icon_path.is_file() else LOGO_PATH
    if icon_path.is_file():
        icon = Image.open(icon_path).convert("RGBA").resize((150, 150))
        canvas.paste(icon, (margin_x, 75), icon)

    title_x = margin_x + 180
    draw.text((title_x, 78), "CloudGameUID", font=title_font, fill=spec.banner_title_color)
    draw.text(
        (title_x, 166),
        "多云游戏共享队列 · 每日任务自动化",
        font=sub_font,
        fill=spec.banner_sub_color,
    )

    badge_text = f"v{CloudGameUID_version}"
    badge_w = int(draw.textlength(badge_text, font=badge_font)) + 34
    badge_h = 46
    badge_x = width - margin_x - badge_w
    badge_y = 92
    draw.rounded_rectangle(
        (badge_x, badge_y, badge_x + badge_w, badge_y + badge_h),
        radius=12,
        fill=(*spec.version_badge_color, 255),
    )
    draw.text((badge_x + 17, badge_y + 8), badge_text, font=badge_font, fill=(255, 255, 255))

    # ── Categories ──
    y = banner_h + 20
    for index, (name, cag, _rows, block) in enumerate(layout):
        cag_bg_path = spec.texture_dir / f"cag_bg_{index % 4}.png"
        if cag_bg_path.is_file():
            cag_bg = Image.open(cag_bg_path).convert("RGBA").resize((width - margin_x * 2, header_h))
            canvas.paste(cag_bg, (margin_x, y), cag_bg)
        draw.text((margin_x + 32, y + 22), name, font=cag_font, fill=spec.cag_title_color)
        desc = str(cag.get("desc", "") or "")
        if desc:
            desc_w = draw.textlength(desc, font=cag_desc_font)
            draw.text(
                (width - margin_x - 32 - desc_w, y + 34),
                desc,
                font=cag_desc_font,
                fill=spec.cag_sub_color,
            )

        item_y = y + header_h + 16
        item_bg_path = spec.texture_dir / "item.png"
        for i, item in enumerate(cag.get("data", [])):
            col = i % columns
            row = i // columns
            x = margin_x + col * (col_w + gap)
            iy = item_y + row * (item_h + gap)
            if item_bg_path.is_file():
                item_bg = Image.open(item_bg_path).convert("RGBA").resize((col_w, item_h))
                canvas.paste(item_bg, (x, iy), item_bg)

            item_name = str(item.get("name", ""))
            icon = _load_icon(spec, item_name).resize((64, 64))
            canvas.paste(icon, (x + 18, iy + 18), icon)

            text_x = x + 96
            text_max = col_w - 96 - 18
            label = item_name
            if item.get("need_admin"):
                label = f"{item_name}（主人）"
            draw.text((text_x, iy + 16), label, font=item_font, fill=(250, 248, 246))
            eg_text = str(item.get("eg", ""))
            eg_lines = _wrap_text(draw, eg_text, eg_font, text_max)[:2]
            for li, line in enumerate(eg_lines):
                draw.text((text_x, iy + 66 + li * 30), line, font=eg_font, fill=(196, 198, 204))
            if item.get("need_ck") or item.get("need_sk"):
                draw.text((text_x, iy + 122), "需登录", font=small_font, fill=(240, 190, 90))

        y += block

    # ── Footer ──
    footer_y = total_h - footer_h + 20
    lines = [
        "⚠️ 风险提示：云游戏自动化可能违反游戏服务条款并存在封禁风险，使用即表示自行承担全部风险。",
        "登录凭证保存在你自建的 CloudGameManager 服务端，请仅在信任的私人 Bot 上使用。",
    ]
    for li, line in enumerate(lines):
        draw.text((margin_x, footer_y + li * 34), line, font=small_font, fill=(176, 176, 182))

    buf = io.BytesIO()
    canvas.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


_HELP_CACHE: dict[tuple[str, int, str], bytes] = {}


async def get_help(
    pm: int = 6,
    *,
    theme: str | None = None,
    enable_cache: bool = True,
) -> Any:
    """返回帮助图消息段；渲染失败时抛出异常，由调用方降级为文本帮助。"""
    spec = get_theme_spec(theme)
    cache_key = (spec.key, int(pm), get_cg_trigger())
    if enable_cache and cache_key in _HELP_CACHE:
        return MessageSegment.image(_HELP_CACHE[cache_key])

    data = get_help_data()
    png = await asyncio.to_thread(render_help_image, data, spec, pm)
    if enable_cache:
        if len(_HELP_CACHE) > 8:
            _HELP_CACHE.clear()
        _HELP_CACHE[cache_key] = png
    logger.debug(f"[CloudGameUID] 帮助图渲染完成: theme={spec.key}, pm={pm}, bytes={len(png)}")
    return MessageSegment.image(png)


__all__ = [
    "HELP_THEME_BLUE",
    "HELP_THEME_RED",
    "THEME_SPECS",
    "HelpThemeSpec",
    "get_help",
    "get_help_data",
    "get_theme_spec",
    "normalize_help_theme",
    "render_help_image",
]
