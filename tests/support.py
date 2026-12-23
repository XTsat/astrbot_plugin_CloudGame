"""Load CloudGameUID modules in isolation (no AstrBot runtime, no bound plugin config)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

PLUGIN_NAME = "astrbot_plugin_CloudGame"


def stub_module(name: str, **attributes: Any) -> ModuleType:
    module = ModuleType(name)
    module.__dict__.update(attributes)
    return module


def package_stub(name: str) -> ModuleType:
    """Package placeholder whose ``__path__`` points at the real repo package."""
    module = stub_module(name)
    candidate = ROOT.joinpath(*name.split("."))
    module.__path__ = [str(candidate)] if candidate.is_dir() else []
    return module


class DummyLogger:
    def info(self, *args, **kwargs):
        pass

    def warning(self, *args, **kwargs):
        pass

    def debug(self, *args, **kwargs):
        pass

    def error(self, *args, **kwargs):
        pass

    def exception(self, *args, **kwargs):
        pass


def plugin_paths_stubs(data_dir: str | Path, plugin_name: str = PLUGIN_NAME) -> dict[str, ModuleType]:
    """Point ``compat.paths.get_plugin_data_dir`` at a temp dir so data files stay isolated."""
    base = Path(data_dir)
    paths = stub_module(
        "CloudGameUID.compat.paths",
        PLUGIN_NAME=plugin_name,
        get_plugin_data_dir=lambda name=plugin_name: base / name,
    )
    # The real ``compat`` package must stay importable so sibling compat modules still load.
    return {
        "CloudGameUID.compat": package_stub("CloudGameUID.compat"),
        "CloudGameUID.compat.paths": paths,
    }


def logger_stubs(logger: Any) -> dict[str, ModuleType]:
    """Replace ``compat.logger.logger`` with a recording logger in load_modules()."""
    return {
        "CloudGameUID.compat": package_stub("CloudGameUID.compat"),
        "CloudGameUID.compat.logger": stub_module("CloudGameUID.compat.logger", logger=logger),
    }


def load_modules(relative_paths: list[str], stubs: dict[str, ModuleType] | None = None) -> dict[str, ModuleType]:
    """Load repo modules by path with an isolated ``sys.modules`` snapshot.

    Keys are the given relative paths (original contract). Extra dotted keys such as
    ``"CloudGameUID.compat.sv"`` expose the dependency modules that were actually
    imported during this load, so tests can inspect registries/stores they share.
    """
    modules: dict[str, ModuleType] = dict(stubs or {})
    for imported in list(modules):
        components = imported.split(".")
        for index in range(1, len(components)):
            package = ".".join(components[:index])
            if package not in modules and package not in sys.modules:
                modules[package] = package_stub(package)

    loaded: dict[str, ModuleType] = {}
    with patch.dict(sys.modules, modules):
        # Drop any repo modules already imported in this process (e.g. by another test
        # module's top-level imports) so every load gets fresh compat/* instances.
        for name in [n for n in sys.modules if n == "CloudGameUID" or n.startswith("CloudGameUID.")]:
            sys.modules.pop(name, None)
        sys.modules.update(modules)

        for rel in relative_paths:
            path = ROOT / rel
            parts = Path(rel).with_suffix("").parts
            if parts[-1] == "__init__":
                name = ".".join(parts[:-1])
                is_pkg = True
            else:
                name = ".".join(parts)
                is_pkg = False

            for index in range(1, len(parts)):
                package = ".".join(parts[:index])
                if package not in sys.modules:
                    sys.modules[package] = package_stub(package)

            spec = importlib.util.spec_from_file_location(name, path)
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            if is_pkg:
                module.__path__ = [str(path.parent)]
            sys.modules[name] = module
            spec.loader.exec_module(module)
            loaded[rel] = module

        dependencies = {
            name: mod
            for name, mod in sys.modules.items()
            if name.startswith("CloudGameUID.") and isinstance(mod, ModuleType)
        }
    loaded.update(dependencies)
    return loaded


# ── Fake AstrBot web bridge (``astrbot.api.web``) ──


class FakeWebResponse(dict):
    """Mimics the JSON response wrapper returned by ``astrbot.api.web``."""

    def __init__(self, payload: dict[str, Any], status_code: int = 200) -> None:
        super().__init__(payload)
        self.status_code = status_code


class FakeAstrBotRequest:
    """Mimics the request proxy exposed by ``astrbot.api.web.request``."""

    def __init__(self) -> None:
        self.query: dict[str, str] = {}
        self._body: Any = {}

    def set_body(self, body: Any) -> None:
        self._body = body

    async def json(self, default: Any = None) -> Any:
        if self._body is None:
            return {} if default is None else default
        return self._body


class FakeAstrBotWeb:
    """Fake of ``astrbot.api.web`` (json_response / error_response / request)."""

    def __init__(self) -> None:
        self.request = FakeAstrBotRequest()
        self.json_calls: list[Any] = []
        self.error_calls: list[tuple[str, int]] = []

    def json_response(self, payload: Any) -> FakeWebResponse:
        self.json_calls.append(payload)
        return FakeWebResponse(payload, 200)

    def error_response(self, message: str = "", *, status_code: int = 400) -> FakeWebResponse:
        self.error_calls.append((message, status_code))
        return FakeWebResponse(
            {"status": "error", "message": message, "data": None},
            status_code,
        )

    def module_stubs(self) -> dict[str, ModuleType]:
        web = stub_module(
            "astrbot.api.web",
            json_response=self.json_response,
            error_response=self.error_response,
            request=self.request,
        )
        api = stub_module("astrbot.api")
        api.web = web
        root = stub_module("astrbot")
        root.api = api
        return {"astrbot": root, "astrbot.api": api, "astrbot.api.web": web}


class FakeWebContext:
    """Fake AstrBot ``Context`` that records ``register_web_api`` registrations."""

    def __init__(self) -> None:
        self.registrations: list[tuple[str, Any, list[str], str]] = []
        self.routes: dict[tuple[str, str], Any] = {}

    def register_web_api(self, route: str, handler: Any, methods: list[str], desc: str = "") -> None:
        self.registrations.append((route, handler, list(methods), desc))
        for method in methods:
            self.routes[(method, route)] = handler
