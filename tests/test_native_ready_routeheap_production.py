"""Verify the production port against the locked preparation histories."""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/workers/nr-routefix"
sys.path.insert(0, str(ROOT / "build/python"))


class ProductionRouteHeap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name != "nt" or not all(importlib.util.find_spec(name) for name in ("unicorn", "capstone")):
            raise unittest.SkipTest("requires Windows and the pinned diffharness dependencies")

        from tools.native_ready.routeheap import capture, native, production, report

        cls.capture = capture
        cls.native = native
        cls.production = production
        cls.build = Path(os.environ.get("STUNTS_TEST_EXECUTABLE", WORK / "sdl3/stunts.exe")).resolve().parent
        cls.observer = Path(os.environ.get("ROUTEHEAP_OBSERVER", capture.OBSERVER)).resolve()
        if not (cls.build / "stunts.exe").is_file() or not (cls.build / "runtime/assets").is_dir():
            raise unittest.SkipTest("requires an isolated port build with runtime assets")
        if not (cls.build / "SDL3.dll").is_file() and not Path("C:/tools/sdl3-3.4.16-i686/bin/SDL3.dll").is_file():
            raise unittest.SkipTest("requires SDL3")
        if not cls.observer.with_name("observer-build.json").is_file() or not cls.observer.is_file():
            raise unittest.SkipTest("requires the sealed DOSBox-X observer")
        if not Path("C:/msys64/mingw32/bin/gdb.exe").is_file():
            raise unittest.SkipTest("requires i686 GDB")
        assets = ROOT / "assets"
        needed = ("MCGA.HDR", "MCGA.DIF", "MCGA.COD", "EGA.CMN", "DEFAULT.RPL", "DEFAULT.TRK",
                  "FAST.TRK", "STCOUN.P3S", "STJAGU.P3S", "STPMIN.P3S", "OPP3.PRE", "MAIN.RES",
                  "GAME.PRE", "AD15.DRV", "PC15.DRV", "CARCOUN.RES", "CARJAGU.RES", "CARPMIN.RES")
        if not all((assets / name).is_file() for name in needed):
            raise unittest.SkipTest("requires local original game assets")
        cls.machine = report.Machine(assets)

    def compare(self, kind, audio, cycle, archive_segment):
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            case = (f"{kind}-{audio}-{cycle}", kind, audio, cycle)
            original = Path(tmp) / "dos"
            port = Path(tmp) / "port"
            track_segment = 0x4577 if audio == "ad15" else 0x4523
            self.capture.run(original / case[0], kind, audio, cycle, self.observer,
                             track=track_segment * 16 - 0x8240,
                             archive=archive_segment * 16 - 0x8240)
            self.native.run(port / case[0], kind, audio, cycle, True, self.build)
            result = self.production.compare(original, port, case, self.machine)
            log = (port / case[0] / "run.log").read_text().splitlines()
            windows = [tuple(map(int, row.split()[1:])) for row in log if row.startswith("window ")]
            return result, windows

    def test_jaguar_preparation_changes_the_route_and_matches_650_states(self):
        result, _ = self.compare("drive", "ad15", 3, 0x539D)
        self.assertEqual(result["native_td3_node10"], 59)
        self.assertEqual(result["native_exact_prefix"], 650)

    def test_countach_second_load_dialog_has_room_and_matches_dos(self):
        for audio, archive in (("ad15", 0x539D), ("pc15", 0x5349)):
            with self.subTest(audio=audio):
                result, windows = self.compare("branch", audio, 1, archive)
                self.assertEqual(windows[-1][0], 23202)
                self.assertGreater(windows[-1][1], 23202)
                self.assertEqual(result["native_changed_costs"], 0)
                self.assertEqual(result["native_exact_prefix"], 50)

    def test_in_place_recompile_keeps_the_fallback(self):
        result, _ = self.compare("branch", "ad15", 2, 0x8A9C)
        self.assertEqual(result["native_changed_costs"], 157)
        self.assertEqual(result["native_exact_prefix"], 50)


if __name__ == "__main__":
    unittest.main()
