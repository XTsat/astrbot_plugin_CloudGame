from __future__ import annotations

from pathlib import Path

from ...compat.paths import get_plugin_data_dir

MAIN_PATH: Path = get_plugin_data_dir()
CONFIG_PATH: Path = MAIN_PATH / "config.json"
TEMP_PATH: Path = MAIN_PATH / "temp"
CGM_BINDINGS_PATH: Path = MAIN_PATH / "cgm_bindings.json"
CGM_SCHEDULES_PATH: Path = MAIN_PATH / "cgm_game_schedules.json"
CGM_SCHEMA_CACHE_PATH: Path = MAIN_PATH / "cgm_schema_cache.json"
CGM_PINS_PATH: Path = MAIN_PATH / "cgm_user_pins.json"
OKWW_BINDINGS_PATH: Path = MAIN_PATH / "okww_bindings.json"
SRA_BINDINGS_PATH: Path = MAIN_PATH / "sra_bindings.json"


def init_dir() -> None:
    for path in (MAIN_PATH, TEMP_PATH):
        path.mkdir(parents=True, exist_ok=True)
    cleanup_temp_files()


def cleanup_temp_files() -> None:
    """Remove leftover temporary QR files inside TEMP_PATH."""
    if not TEMP_PATH.is_dir():
        return
    for pattern in ("okww_login_*.gif", "cgm_login_*.gif"):
        for item in TEMP_PATH.glob(pattern):
            try:
                item.unlink(missing_ok=True)
            except OSError:
                pass


init_dir()
