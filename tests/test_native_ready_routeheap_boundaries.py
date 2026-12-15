"""Original-machine expectations. No native build or captured proprietary data in fixtures."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

TREE = Path(__file__).resolve().parents[1]
ROOT = next(p for p in Path(__file__).resolve().parents if (p / "layout/oracle.lock.json").exists())
sys.path[:0] = [str(TREE / "tools/native_ready"), str(ROOT), str(ROOT / "build/python")]
WORK = ROOT / "build/workers/nr-routeheap"
ASSETS = ROOT / "assets"
LOCK = json.loads((ROOT / "layout/oracle.lock.json").read_text())
OBSERVER = Path(os.environ.get("ROUTEHEAP_OBSERVER", ROOT / "build/workers/replaycorpus/observer/dosbox-x.exe"))
DATA = json.loads((TREE / "docs/native-ready/data/route-heap.json").read_text())
READY = all((ASSETS / name).is_file() for name in LOCK["inputs"]) and all(
    importlib.util.find_spec(name) for name in ("capstone", "unicorn"))


@unittest.skipUnless(READY, "needs locked original assets and diffharness dependencies")
class RouteHeap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from routeheap import report
        cls.probe = report
        cls.machine = report.Machine(ASSETS)

    def needs(self, *files):
        if not all((ASSETS / f).is_file() for f in files):
            self.skipTest("missing local original assets")

    def test_sentinels_reach_aero_only_at_899_and_900(self):
        self.needs("OPP1.PRE")
        for count, writes in [(898, []), (899, [1]), (900, [0, 1])]:
            with self.subTest(count=count):
                result = self.probe.guard(self.machine, count)
                self.assertEqual(result["last_word"], count + 2)
                self.assertEqual(result["aero_writes"], writes)

    def test_auxiliary_offset_control(self):
        _, positions = self.machine.auxiliary_probe()
        self.assertEqual(positions, [[-384, 640], [128, 1152]])

    def test_cost_producers_and_default_fork(self):
        self.needs("OPP3.PRE", "STPMIN.P3S", "STCOUN.P3S", "STJAGU.P3S",
                   "DEFAULT.RPL", "DEFAULT.TRK", "FAST.TRK")
        for j, offset, sums, node in [(0,None,[2370,3078],10), (1,2401,[2419,3591],10),
                                      (2,None,[2199,3024],10), (3,1953,[3675,3552],59)]:
            with self.subTest(history=j):
                *_, source, costs = self.probe.costs(j)
                self.assertEqual(source, offset)
                self.assertEqual(len(costs), 256)
                actual, path = self.probe.branches(costs)
                self.assertEqual((actual, path[10]), (sums, node))
                for driver in ("ad15", "pc15"):
                    observed = DATA["cases"][f"branch-{driver}-{j}"]
                    self.assertEqual(self.probe.sha(costs), observed["costs_sha256"])
                    self.assertEqual(path[10], observed["td3_node10"])
                    self.assertEqual(path[-3:], [0,0,1])

    @unittest.skipUnless(os.name == "nt" and OBSERVER.is_file() and
                         OBSERVER.with_name("observer-build.json").is_file(), "needs sealed DOSBox-X observer")
    def test_observer_history_and_marker(self):
        from routeheap.capture import DEAD, run
        self.needs("DEFAULT.RPL", "DEFAULT.TRK", "FAST.TRK", "STJAGU.P3S", "STPMIN.P3S",
                   "MAIN.RES", "GAME.PRE", "AD15.DRV", "PC15.DRV", "OPP3.PRE", "CARJAGU.RES", "CARPMIN.RES")
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            for kind, audio, cycle, segment, archive in (
                ("branch","ad15",3,0x4577,21405*16-0x8240),
                ("row","pc15",0,0x4523,None),
                ("dead","ad15",0,0x4577,None),
                ("dead","pc15",0,0x4523,None),
            ):
                with self.subTest(kind=kind, driver=audio):
                    if kind == "dead" and not DEAD.exists():
                        self.skipTest("needs local ZCT069 community replay")
                    name = f"{kind}-{audio}-{cycle}"
                    folder = Path(tmp) / name
                    run(folder, kind, audio, cycle, OBSERVER, track=segment*16-0x8240, archive=archive)
                    actual = self.probe.measure(folder, None, self.machine, kind, audio, cycle)
                    expected = {k:v for k,v in DATA["cases"][name].items() if not k.startswith("native_")}
                    self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
