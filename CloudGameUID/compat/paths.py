"""数据目录适配：插件数据统一落在 AstrBot 的 ``data/plugin_data/<插件名>/``。"""

from __future__ import annotations

from pathlib import Path
import tempfile

PLUGIN_NAME = "astrbot_plugin_CloudGame"


def get_plugin_data_dir(plugin_name: str = PLUGIN_NAME) -> Path:
    try:  # pragma: no cover - AstrBot runtime always provides this module
        from astrbot.api.util import get_astrbot_plugin_data_path

        return Path(get_astrbot_plugin_data_path()) / plugin_name
    except Exception:
        pass
    try:  # pragma: no cover - older AstrBot layout
        from astrbot.core.utils.astrbot_path import get_astrbot_plugin_data_path

        return Path(get_astrbot_plugin_data_path()) / plugin_name
    except Exception:
        # standalone test environment
        return Path(tempfile.gettempdir()) / "astrbot_plugin_data" / plugin_name


__all__ = ["PLUGIN_NAME", "get_plugin_data_dir"]
