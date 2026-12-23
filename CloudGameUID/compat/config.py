"""配置适配：用 AstrBot 的 ``AstrBotConfig`` 承载原先 gsuid_core 的插件配置。

旧代码通过 ``cgconfig.get_config(KEY).data`` 读取、``cgconfig.set_config(KEY, value)``
写入。这里保留同样的接口，键在 AstrBot 的分组嵌套字典中递归查找，因此
``_conf_schema.json`` 可以按类别分组而不影响旧代码。
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any


class GSC:
    """一条配置项定义的通用容器（对齐 gsuid_core 配置模型的最小字段集）。"""

    def __init__(
        self,
        name: str,
        desc: str,
        data: Any,
        *,
        secret: bool = False,
        options: Iterable[str] | None = None,
        min_value: Any = None,
        max_value: Any = None,
    ) -> None:
        self.name = name
        self.desc = desc
        self.data = data
        self.secret = secret
        self.options = list(options) if options is not None else None
        self.min_value = min_value
        self.max_value = max_value

    @property
    def title(self) -> str:
        """gsuid_core 配置模型里的字段名（``name``）的旧称呼。"""
        return self.name

    @property
    def kw(self) -> dict[str, Any]:
        """构造时的额外关键字参数（供旧测试/旧代码读取 ``secret`` 等标记）。"""
        extra: dict[str, Any] = {}
        if self.secret:
            extra["secret"] = True
        if self.options is not None:
            extra["options"] = list(self.options)
        if self.min_value is not None:
            extra["min_value"] = self.min_value
        if self.max_value is not None:
            extra["max_value"] = self.max_value
        return extra


class GsStrConfig(GSC):
    pass


class GsIntConfig(GSC):
    pass


class GsFloatConfig(GSC):
    pass


class GsBoolConfig(GSC):
    pass


class GsListStrConfig(GSC):
    pass


class GsTimeRConfig(GSC):
    pass


class GsDivider(GSC):
    """仅用于旧配置界面的分割线；AstrBot 分组由 schema 的 object 表达，这里只保留数据。"""


# ── 活动配置绑定 ──

_ACTIVE_CONFIG: Any = None


def bind_config(config: Any) -> None:
    """绑定当前插件实例的 ``AstrBotConfig``（由 main.py 在初始化时调用）。"""
    global _ACTIVE_CONFIG
    _ACTIVE_CONFIG = config


def _iter_nested(config: Any, path: tuple[str, ...] = ()) -> Iterable[tuple[tuple[str, ...], Any]]:
    if not isinstance(config, dict):
        return
    for key, value in config.items():
        current = (*path, key)
        yield current, value
        if isinstance(value, dict):
            yield from _iter_nested(value, current)


def _locate(config: Any, key: str) -> tuple[str, ...] | None:
    for path, _ in _iter_nested(config):
        if path[-1] == key and len(path) >= 1:
            return path
    return None


def _get_nested(config: Any, path: tuple[str, ...]) -> Any:
    node = config
    for part in path:
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _set_nested(config: Any, path: tuple[str, ...], value: Any) -> bool:
    node = config
    for part in path[:-1]:
        if not isinstance(node, dict) or part not in node or not isinstance(node[part], dict):
            return False
        node = node[part]
    if isinstance(node, dict):
        node[path[-1]] = value
        return True
    return False


class _ConfigEntry:
    """``cgconfig.get_config(key)`` 的返回值，兼容旧代码的 ``.data`` 访问。"""

    def __init__(self, store: StringConfig, key: str) -> None:
        self._store = store
        self._key = key

    @property
    def data(self) -> Any:
        return self._store._read(self._key)

    def set_data(self, value: Any) -> None:
        self._store.set_config(self._key, value)


class StringConfig:
    """gsuid_core ``StringConfig`` 的最小兼容实现。"""

    def __init__(
        self,
        name: str,
        config_path: Path | str,
        config_default: dict[str, GSC] | None = None,
    ) -> None:
        self.name = name
        self.config_path = Path(config_path)
        self.config_default: dict[str, GSC] = dict(config_default or {})

    def _read(self, key: str) -> Any:
        config = _ACTIVE_CONFIG
        if config is not None:
            path = _locate(config, key)
            if path is not None:
                value = _get_nested(config, path)
                if value is not None:
                    return value
        entry = self.config_default.get(key)
        if entry is None:
            return None
        return entry.data

    def get_config(self, key: str) -> _ConfigEntry:
        return _ConfigEntry(self, key)

    def set_value(self, key: str, value: Any) -> None:
        """旧测试/旧工具使用的别名。"""
        self.set_config(key, value)

    def set_config(self, key: str, value: Any) -> None:
        config = _ACTIVE_CONFIG
        if config is None:
            entry = self.config_default.get(key)
            if entry is not None:
                entry.data = value
            return
        path = _locate(config, key)
        if path is None:
            # 未知键：平铺写入根配置，保持可读
            config[key] = value
        else:
            _set_nested(config, path, value)
        save = getattr(config, "save_config", None)
        if callable(save):
            save()


__all__ = [
    "GSC",
    "GsBoolConfig",
    "GsDivider",
    "GsFloatConfig",
    "GsIntConfig",
    "GsListStrConfig",
    "GsStrConfig",
    "GsTimeRConfig",
    "StringConfig",
    "bind_config",
]
