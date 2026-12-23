from __future__ import annotations

import importlib.util
import tempfile
import unittest
from unittest.mock import patch

from tests.support import load_modules, plugin_paths_stubs

_HAS_PIL = importlib.util.find_spec("PIL") is not None


class HelpThemeTests(unittest.IsolatedAsyncioTestCase):
    def _load(self) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            return load_modules(
                [
                    "CloudGameUID/version.py",
                    "CloudGameUID/cloudgameuid_config/config_default.py",
                    "CloudGameUID/cloudgameuid_config/cg_config.py",
                    "CloudGameUID/cloudgameuid_help/get_help.py",
                ],
                plugin_paths_stubs(tmp),
            )

    def test_theme_assets_normalize_and_config_switch(self) -> None:
        loaded = self._load()
        cfg_default = loaded["CloudGameUID/cloudgameuid_config/config_default.py"]
        cg_cfg = loaded["CloudGameUID/cloudgameuid_config/cg_config.py"]
        help_mod = loaded["CloudGameUID/cloudgameuid_help/get_help.py"]

        theme_cfg = cfg_default.CONFIG_DEFAULT["CGHelpTheme"]
        self.assertEqual(theme_cfg.data, "红黑")
        self.assertEqual(theme_cfg.options, ["红黑", "蓝紫"])

        # Both theme directories and required texture/icon files exist
        for key in ("红黑", "蓝紫"):
            spec = help_mod.THEME_SPECS[key]
            self.assertTrue(spec.texture_dir.is_dir(), key)
            self.assertTrue(spec.icon_dir.is_dir(), key)
            for fname in (
                "banner_bg.jpg",
                "bg.jpg",
                "item.png",
                "cag_bg_0.png",
                "cag_bg_1.png",
                "cag_bg_2.png",
                "cag_bg_3.png",
            ):
                self.assertTrue((spec.texture_dir / fname).is_file(), f"{key}:{fname}")
            self.assertTrue(spec.plugin_icon_path.is_file(), f"{key}:plugin_icon")

        # Red / blue themes are visibly distinct (version badge + banner colors)
        red = help_mod.THEME_SPECS["红黑"]
        blue = help_mod.THEME_SPECS["蓝紫"]
        self.assertEqual(red.version_badge_color, (196, 34, 50))
        self.assertEqual(blue.version_badge_color, (22, 168, 148))
        self.assertNotEqual(red.texture_dir, blue.texture_dir)

        # Normalization aliases
        self.assertEqual(help_mod.normalize_help_theme("红黑"), "红黑")
        self.assertEqual(help_mod.normalize_help_theme("red"), "红黑")
        self.assertEqual(help_mod.normalize_help_theme(""), "红黑")
        self.assertEqual(help_mod.normalize_help_theme("蓝紫"), "蓝紫")
        self.assertEqual(help_mod.normalize_help_theme("blue"), "蓝紫")
        self.assertEqual(help_mod.normalize_help_theme("purple"), "蓝紫")
        self.assertEqual(help_mod.normalize_help_theme("v1"), "蓝紫")

        # Default (no explicit theme) follows the live config value
        self.assertEqual(help_mod.normalize_help_theme(None), "红黑")
        cg_cfg.cgconfig.set_value("CGHelpTheme", "蓝紫")
        self.assertEqual(cg_cfg.get_cg_help_theme(), "蓝紫")
        self.assertEqual(help_mod.normalize_help_theme(None), "蓝紫")
        self.assertEqual(help_mod.get_theme_spec().key, "蓝紫")

    def test_get_help_data_applies_custom_triggers(self) -> None:
        loaded = self._load()
        cg_cfg = loaded["CloudGameUID/cloudgameuid_config/cg_config.py"]
        help_mod = loaded["CloudGameUID/cloudgameuid_help/get_help.py"]

        # Default triggers keep the shipped text untouched
        default_data = help_mod.get_help_data()
        self.assertEqual(default_data["全局队列"]["data"][0]["eg"], "cg队列 / cg状态")
        self.assertEqual(default_data["星穹铁道 · SRA"]["data"][0]["eg"], "sra扫码登录[别名]")
        self.assertEqual(default_data["鸣潮 · OK-WW"]["data"][0]["eg"], "okww登录[别名] (私聊)")

        cg_cfg.cgconfig.set_value("CGTrigger", "cloud")
        cg_cfg.cgconfig.set_value("SRATrigger", "star")
        cg_cfg.cgconfig.set_value("OKWWTrigger", "ww")
        data = help_mod.get_help_data()
        self.assertEqual(data["全局队列"]["data"][0]["eg"], "cloud队列 / cloud状态")
        self.assertEqual(data["星穹铁道 · SRA"]["data"][0]["eg"], "star扫码登录[别名]")
        self.assertEqual(data["鸣潮 · OK-WW"]["data"][0]["eg"], "ww登录[别名] (私聊)")

        # Non-trigger occurrences (e.g. plain latin words) are not rewritten
        self.assertNotIn("cloud", str(default_data["全局队列"]["data"][0]["eg"]))

    async def test_get_help_caches_per_theme_and_returns_image_segment(self) -> None:
        loaded = self._load()
        cg_cfg = loaded["CloudGameUID/cloudgameuid_config/cg_config.py"]
        help_mod = loaded["CloudGameUID/cloudgameuid_help/get_help.py"]

        rendered: list[tuple[str, int]] = []

        def fake_render(help_data, spec, pm=6):
            _ = help_data
            rendered.append((spec.key, int(pm)))
            return b"fake-png-bytes"

        with patch.object(help_mod, "render_help_image", fake_render):
            seg1 = await help_mod.get_help(pm=0)
            self.assertEqual(seg1, {"type": "image", "data": b"fake-png-bytes"})
            self.assertEqual(rendered, [("红黑", 0)])

            # Same theme + pm hits the cache (no second render)
            seg2 = await help_mod.get_help(pm=0)
            self.assertEqual(seg2, seg1)
            self.assertEqual(rendered, [("红黑", 0)])

            # Switching config to 蓝紫 uses a new cache key and blue assets immediately
            cg_cfg.cgconfig.set_value("CGHelpTheme", "蓝紫")
            seg3 = await help_mod.get_help(pm=0)
            self.assertEqual(seg3, {"type": "image", "data": b"fake-png-bytes"})
            self.assertEqual(rendered, [("红黑", 0), ("蓝紫", 0)])

            # Changing the global trigger also invalidates (help text itself changes)
            cg_cfg.cgconfig.set_value("CGTrigger", "cloud")
            await help_mod.get_help(pm=0)
            self.assertEqual(rendered, [("红黑", 0), ("蓝紫", 0), ("蓝紫", 0)])

            # enable_cache=False always re-renders
            await help_mod.get_help(pm=0, enable_cache=False)
            self.assertEqual(len(rendered), 4)

    @unittest.skipIf(_HAS_PIL, "Pillow installed; missing-PIL degradation path not exercised")
    async def test_get_help_without_pillow_raises_for_caller_fallback(self) -> None:
        loaded = self._load()
        help_mod = loaded["CloudGameUID/cloudgameuid_help/get_help.py"]

        data = help_mod.get_help_data()
        with self.assertRaises(ImportError):
            help_mod.render_help_image(data, help_mod.THEME_SPECS["红黑"], 6)

        # cloudgameuid_core catches this exception and degrades to text help
        with self.assertRaises(ImportError):
            await help_mod.get_help(pm=6)

    @unittest.skipUnless(_HAS_PIL, "Pillow not installed")
    async def test_render_help_image_produces_png_bytes(self) -> None:
        loaded = self._load()
        help_mod = loaded["CloudGameUID/cloudgameuid_help/get_help.py"]

        png = help_mod.render_help_image(help_mod.get_help_data(), help_mod.THEME_SPECS["红黑"], 6)
        self.assertTrue(png.startswith(b"\x89PNG"))
        segment = await help_mod.get_help(pm=6)
        self.assertEqual(segment["type"], "image")
        self.assertTrue(segment["data"].startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
