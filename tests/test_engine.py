"""Comprehensive unit tests for SensCalc math engine, game database, and storage."""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

from sens_calc.engine import (
    cm_per_360_from_dpc,
    compute_ads_multipliers,
    compute_fov_metrics,
    compute_fov_scale_factor,
    convert_from_cm360,
    convert_sensitivity,
    deg_per_count,
    dpc_from_cm_per_360,
    format_sens,
    sens_from_deg_per_count,
    setting_from_actual_vfov,
)
from sens_calc.games import BUILTIN_GAMES, get_game_map
from sens_calc.models import (
    ConversionMethod,
    ConversionRequest,
    FovType,
    GameProfile,
    SavedProfile,
)
from sens_calc.storage import StorageManager


class TestFovMath(unittest.TestCase):
    def test_cs2_4_3_base_to_16_9(self) -> None:
        m = compute_fov_metrics(90.0, FovType.HFOV_4_3, 16.0 / 9.0)
        self.assertAlmostEqual(m.actual_vfov, 73.739795, places=4)
        self.assertAlmostEqual(m.actual_hfov, 106.260205, places=4)

    def test_valorant_vfov_to_16_9(self) -> None:
        m = compute_fov_metrics(70.5328, FovType.VFOV, 16.0 / 9.0)
        self.assertAlmostEqual(m.actual_hfov, 103.0, places=3)

    def test_ow2_16_9_matches_valorant_vfov(self) -> None:
        m = compute_fov_metrics(103.0, FovType.HFOV_16_9, 16.0 / 9.0)
        self.assertAlmostEqual(m.actual_vfov, 70.5328, places=3)
        self.assertAlmostEqual(m.actual_hfov, 103.0, places=4)

    def test_fov_roundtrip_all_types(self) -> None:
        for ar in (4.0 / 3.0, 16.0 / 10.0, 16.0 / 9.0, 3440.0 / 1440.0):
            for ft in FovType:
                original = 85.0
                m = compute_fov_metrics(original, ft, ar)
                recovered = setting_from_actual_vfov(m.actual_vfov, ft, ar)
                self.assertAlmostEqual(recovered, original, places=6)

    def test_r6_matched_fov_for_cs2_default(self) -> None:
        cs2_m = compute_fov_metrics(90.0, FovType.HFOV_4_3, 16.0 / 9.0)
        r6_setting = setting_from_actual_vfov(cs2_m.actual_vfov, FovType.VFOV, 16.0 / 9.0)
        self.assertAlmostEqual(r6_setting, 73.7398, places=3)


class TestSensitivityConversion(unittest.TestCase):
    def setUp(self) -> None:
        self.games = get_game_map()

    def test_cs2_to_valorant_360(self) -> None:
        req = ConversionRequest(
            source_game=self.games["cs2"],
            target_game=self.games["valorant"],
            source_sens=2.0,
            source_dpi=800,
            target_dpi=800,
            source_fov=90.0,
            target_fov=70.5328,
            method=ConversionMethod.DISTANCE_360,
        )
        res = convert_sensitivity(req)
        # 2.0 * (0.022 / 0.07) = 0.628571...
        self.assertAlmostEqual(res.target_sens, 2.0 * 0.022 / 0.07, places=6)
        self.assertAlmostEqual(res.source_cm_360, res.target_cm_360, places=6)
        # 360 / (0.022 * 2 * 800) * 2.54 = 25.97727...
        self.assertAlmostEqual(res.source_cm_360, 25.977273, places=4)

    def test_dpi_change_preserves_cm360(self) -> None:
        req = ConversionRequest(
            source_game=self.games["cs2"],
            target_game=self.games["cs2"],
            source_sens=1.6,
            source_dpi=800,
            target_dpi=1600,
            source_fov=90.0,
            target_fov=90.0,
            method=ConversionMethod.DISTANCE_360,
        )
        res = convert_sensitivity(req)
        self.assertAlmostEqual(res.target_sens, 0.8, places=6)
        self.assertAlmostEqual(res.source_cm_360, res.target_cm_360, places=6)
        self.assertAlmostEqual(res.source_edpi, res.target_edpi, places=4)

    def test_cs2_to_overwatch2_and_deadlock(self) -> None:
        req_ow = ConversionRequest(
            source_game=self.games["cs2"],
            target_game=self.games["overwatch2"],
            source_sens=1.5,
            source_dpi=800,
            target_dpi=800,
            source_fov=90.0,
            target_fov=103.0,
        )
        self.assertAlmostEqual(convert_sensitivity(req_ow).target_sens, 5.0, places=5)

        req_dl = ConversionRequest(
            source_game=self.games["cs2"],
            target_game=self.games["deadlock"],
            source_sens=2.0,
            source_dpi=800,
            target_dpi=800,
            source_fov=90.0,
            target_fov=90.0,
        )
        self.assertAlmostEqual(convert_sensitivity(req_dl).target_sens, 1.0, places=6)

    def test_valorant_to_marvel_rivals(self) -> None:
        req = ConversionRequest(
            source_game=self.games["valorant"],
            target_game=self.games["marvel_rivals"],
            source_sens=0.3,
            source_dpi=800,
            target_dpi=800,
            source_fov=70.5328,
            target_fov=90.0,
        )
        # 0.07 / 0.0175 == 4.0 exactly
        self.assertAlmostEqual(convert_sensitivity(req).target_sens, 1.2, places=6)

    def test_r6_custom_multiplier(self) -> None:
        req_default = ConversionRequest(
            source_game=self.games["cs2"],
            target_game=self.games["r6siege"],
            source_sens=1.5,
            source_dpi=800,
            target_dpi=800,
            source_fov=90.0,
            target_fov=84.0,
            target_multiplier=0.02,
        )
        req_fine = ConversionRequest(
            source_game=self.games["cs2"],
            target_game=self.games["r6siege"],
            source_sens=1.5,
            source_dpi=800,
            target_dpi=800,
            source_fov=90.0,
            target_fov=84.0,
            target_multiplier=0.002,
        )
        r1 = convert_sensitivity(req_default)
        r2 = convert_sensitivity(req_fine)
        self.assertAlmostEqual(r2.target_sens, r1.target_sens * 10.0, places=5)

    def test_minecraft_cubic_exact_formula(self) -> None:
        mc = self.games["minecraft"]
        # At 100% slider (s=0.5), dpc = 1.2 * (0.3 + 0.2)^3 = 0.15 deg/count
        dpc = deg_per_count(mc, 100.0, 90.0)
        self.assertAlmostEqual(dpc, 0.15, places=8)
        recovered = sens_from_deg_per_count(mc, dpc, 90.0)
        self.assertAlmostEqual(recovered, 100.0, places=6)

    def test_pubg_exponential_roundtrip(self) -> None:
        pubg = self.games["pubg"]
        # At sens=50, FOV=90 -> 0.002 * 10 * (90/36) = 0.05 deg/count -> 22.86 cm/360 @ 800 DPI
        dpc = deg_per_count(pubg, 50.0, 90.0)
        self.assertAlmostEqual(dpc, 0.05, places=8)
        self.assertAlmostEqual(cm_per_360_from_dpc(dpc, 800), 22.86, places=4)
        self.assertAlmostEqual(sens_from_deg_per_count(pubg, dpc, 90.0), 50.0, places=6)

    def test_warframe_affine_roundtrip(self) -> None:
        wf = self.games["warframe"]
        dpc = deg_per_count(wf, 10.0, 78.0)
        self.assertAlmostEqual(dpc, 0.00756613 * 10.0 + 0.0343897, places=8)
        self.assertAlmostEqual(sens_from_deg_per_count(wf, dpc, 78.0), 10.0, places=6)

    def test_cod_classic_vs_modern_split(self) -> None:
        self.assertAlmostEqual(self.games["cod_bo2"].yaw, 0.022, places=6)
        self.assertAlmostEqual(self.games["cod_bo7"].yaw, 0.0066, places=6)
        self.assertGreaterEqual(len(BUILTIN_GAMES), 55)
        # Ensure all built-in game IDs are unique
        ids = [g.id for g in BUILTIN_GAMES]
        self.assertEqual(len(ids), len(set(ids)))

    def test_all_builtin_games_roundtrip(self) -> None:
        for game in BUILTIN_GAMES:
            with self.subTest(game=game.id):
                dpc = deg_per_count(game, game.default_sens, game.default_fov)
                self.assertGreater(dpc, 0.0)
                recovered = sens_from_deg_per_count(game, dpc, game.default_fov)
                self.assertAlmostEqual(recovered, game.default_sens, places=5)
                cm = cm_per_360_from_dpc(dpc, 800)
                dpc_back = dpc_from_cm_per_360(cm, 800)
                self.assertAlmostEqual(dpc_back, dpc, places=8)
                sens_direct = convert_from_cm360(game, cm, 800, target_fov=game.default_fov)
                self.assertAlmostEqual(sens_direct, game.default_sens, places=5)
                self.assertTrue(len(format_sens(sens_direct, game)) > 0)


class TestMonitorDistanceAndAds(unittest.TestCase):
    def test_focal_length_equals_0_percent_mdh_and_mdv(self) -> None:
        ar = 16.0 / 9.0
        f1 = compute_fov_metrics(103.0, FovType.HFOV_16_9, ar)
        f2 = compute_fov_metrics(51.0, FovType.HFOV_16_9, ar)
        fl = compute_fov_scale_factor(f1, f2, ConversionMethod.FOCAL_LENGTH)
        mdh0 = compute_fov_scale_factor(f1, f2, ConversionMethod.MDH, 0.0)
        mdv0 = compute_fov_scale_factor(f1, f2, ConversionMethod.MDV, 0.0)
        self.assertAlmostEqual(fl, mdh0, places=8)
        self.assertAlmostEqual(fl, mdv0, places=8)
        # Classic OW2 Widowmaker 0% relative zoom ≈ 0.3794 (at 51° vs 103°)
        expected = math.tan(math.radians(51.0 / 2.0)) / math.tan(math.radians(103.0 / 2.0))
        self.assertAlmostEqual(fl, expected, places=8)

    def test_mdh_100_equals_hfov_ratio(self) -> None:
        ar = 16.0 / 9.0
        f1 = compute_fov_metrics(103.0, FovType.HFOV_16_9, ar)
        f2 = compute_fov_metrics(51.0, FovType.HFOV_16_9, ar)
        mdh100 = compute_fov_scale_factor(f1, f2, ConversionMethod.MDH, 100.0)
        self.assertAlmostEqual(mdh100, 51.0 / 103.0, places=8)

    def test_mdv_133_equals_mdh_75_on_16_9(self) -> None:
        ar = 16.0 / 9.0
        f1 = compute_fov_metrics(120.0, FovType.HFOV_16_9, ar)
        f2 = compute_fov_metrics(60.0, FovType.HFOV_16_9, ar)
        mdh75 = compute_fov_scale_factor(f1, f2, ConversionMethod.MDH, 75.0)
        mdv133 = compute_fov_scale_factor(f1, f2, ConversionMethod.MDV, 133.3333333)
        self.assertAlmostEqual(mdh75, mdv133, places=6)

    def test_ads_multipliers_helper(self) -> None:
        res = compute_ads_multipliers(
            hip_fov_setting=103.0,
            hip_fov_type=FovType.HFOV_16_9,
            ads_fov_setting=50.9419,
            ads_fov_type=FovType.HFOV_16_9,
            aspect_ratio=16.0 / 9.0,
            hip_cm_360=35.0,
        )
        self.assertAlmostEqual(res.focal_length_mult, 0.3789, places=3)
        self.assertGreater(res.ads_cm_360_focal, res.hip_cm_360)
        self.assertLess(res.focal_length_mult, res.mdh_100_mult)


class TestStoragePersistence(unittest.TestCase):
    def test_state_profiles_and_custom_games_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = StorageManager(Path(tmp))

            mgr.save_state({"source_game_id": "valorant", "source_dpi": 1600})
            self.assertEqual(mgr.load_state()["source_dpi"], 1600)

            prof = SavedProfile(
                id="p1",
                name="Main Val",
                game_id="valorant",
                sens=0.22,
                dpi=1600,
                fov=70.5328,
                notes="G-Wolves 4K",
            )
            mgr.save_profiles([prof])
            loaded_profs = mgr.load_profiles()
            self.assertEqual(len(loaded_profs), 1)
            self.assertEqual(loaded_profs[0].name, "Main Val")
            self.assertAlmostEqual(loaded_profs[0].sens, 0.22)

            cg = GameProfile(
                id="custom_test_1",
                name="My Custom Shooter",
                category="Custom",
                engine="UE5",
                yaw=0.0314,
                fov_type=FovType.VFOV,
                default_fov=75.0,
                min_fov=60.0,
                max_fov=100.0,
                is_custom=True,
            )
            mgr.save_custom_games([cg])
            loaded_games = mgr.load_custom_games()
            self.assertEqual(len(loaded_games), 1)
            self.assertEqual(loaded_games[0].name, "My Custom Shooter")
            self.assertAlmostEqual(loaded_games[0].yaw, 0.0314)

    def test_windows_appdata_config_dir(self) -> None:
        from unittest import mock
        from sens_calc import storage

        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.object(storage.sys, "platform", "win32"),
                mock.patch.dict(storage.os.environ, {"APPDATA": tmp}, clear=False),
            ):
                cfg = storage.get_config_dir()
                self.assertEqual(cfg, Path(tmp) / "RSC")
                self.assertTrue(cfg.is_dir())


class TestUpdater(unittest.TestCase):
    def test_version_parsing_and_comparison(self) -> None:
        from sens_calc.updater import is_newer_version, parse_version

        self.assertEqual(parse_version("v1.2.0"), (1, 2, 0))
        self.assertEqual(parse_version("2.0"), (2, 0))
        self.assertTrue(is_newer_version("v1.2.1", "1.2.0"))
        self.assertTrue(is_newer_version("2.0.0", "1.9.9"))
        self.assertFalse(is_newer_version("1.2.0", "1.2.0"))
        self.assertFalse(is_newer_version("v1.1.9", "1.2.0"))

    def test_fetch_latest_release_selects_platform_asset(self) -> None:
        import io
        import json
        from unittest import mock
        from sens_calc import updater

        payload = {
            "tag_name": "v1.3.0",
            "html_url": "https://github.com/Rutialty/RSC/releases/tag/v1.3.0",
            "body": "Added new games!",
            "assets": [
                {
                    "name": "RSC.exe",
                    "size": 35000000,
                    "browser_download_url": "https://example.com/RSC.exe",
                },
                {
                    "name": "rsc",
                    "size": 34000000,
                    "browser_download_url": "https://example.com/rsc",
                },
            ],
        }

        class FakeResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with (
            mock.patch.object(updater.sys, "platform", "win32"),
            mock.patch.object(
                updater.urllib.request,
                "urlopen",
                return_value=FakeResp(json.dumps(payload).encode("utf-8")),
            ),
        ):
            info = updater.fetch_latest_release()
            self.assertEqual(info.version, "1.3.0")
            self.assertEqual(info.platform_info.os_key, "windows")
            self.assertEqual(info.asset_name, "RSC.exe")
            self.assertEqual(info.download_url, "https://example.com/RSC.exe")

        with (
            mock.patch.object(updater.sys, "platform", "linux"),
            mock.patch.object(
                updater.urllib.request,
                "urlopen",
                return_value=FakeResp(json.dumps(payload).encode("utf-8")),
            ),
        ):
            info_lin = updater.fetch_latest_release()
            self.assertEqual(info_lin.platform_info.os_key, "linux")
            self.assertEqual(info_lin.asset_name, "rsc")
            self.assertEqual(info_lin.download_url, "https://example.com/rsc")

        with (
            mock.patch.object(updater.sys, "platform", "darwin"),
            mock.patch.object(
                updater.urllib.request,
                "urlopen",
                return_value=FakeResp(json.dumps(payload).encode("utf-8")),
            ),
        ):
            info_mac = updater.fetch_latest_release()
            self.assertEqual(info_mac.platform_info.os_key, "macos")
            self.assertIsNone(info_mac.download_url)

    def test_clean_subprocess_env_strips_pyinstaller_vars(self) -> None:
        import os
        from unittest import mock
        from sens_calc import updater

        fake_mei = "/tmp/_MEI99999"
        fake_env = {
            "PATH": os.pathsep.join([fake_mei, "/usr/bin"]),
            "_MEIPASS2": fake_mei,
            "_PYI_APPLICATION_HOME_DIR": fake_mei,
            "_PYI_PARENT_PROCESS_LEVEL": "1",
            "PYTHONHOME": fake_mei,
            "KEEP_ME": "yes",
        }
        with (
            mock.patch.dict(updater.os.environ, fake_env, clear=True),
            mock.patch.object(updater.sys, "_MEIPASS", fake_mei, create=True),
        ):
            cleaned = updater.clean_subprocess_env()
            self.assertEqual(cleaned.get("KEEP_ME"), "yes")
            self.assertNotIn("_MEIPASS2", cleaned)
            self.assertNotIn("_PYI_APPLICATION_HOME_DIR", cleaned)
            self.assertNotIn("_PYI_PARENT_PROCESS_LEVEL", cleaned)
            self.assertNotIn("PYTHONHOME", cleaned)
            self.assertNotIn(fake_mei, cleaned["PATH"])


if __name__ == "__main__":
    unittest.main()
