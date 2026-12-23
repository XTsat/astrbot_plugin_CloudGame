"""二维码生成：代替 gsuid_core 的 ``get_qrcode_base64``。"""

from __future__ import annotations

import asyncio
import base64
import io
from pathlib import Path


def _write_bytes(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    except OSError:
        pass


async def get_qrcode_base64(text: str, save_path: Path | None = None, bot_id: str = "") -> str:
    """把文本渲染成二维码 PNG，返回原始 base64（不带 ``base64://`` 前缀）。

    依赖 ``qrcode``（AstrBot 运行环境已自带）；缺失时抛出异常，由调用方回退为纯文本链接。
    """
    import qrcode  # lazy import: optional dependency

    img = qrcode.make(text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()
    if save_path is not None:
        await asyncio.to_thread(_write_bytes, Path(save_path), data)
    return base64.b64encode(data).decode("ascii")


__all__ = ["get_qrcode_base64"]
