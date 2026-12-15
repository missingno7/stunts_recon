import hashlib
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.native_ready.track.catalog import ROOT
from tools.native_ready.track.model import (
    EditPlane, LegacyExport, Placement, SyntaxStatus, Track, TrackEditor, TrackError,
    check_editor_syntax, compile_route, legacy_export, legacy_paths,
)
from tests.test_native_ready_track_model import make_track


class EditorTest(unittest.TestCase):
    def test_dosbox_editor_trace(self):
        path = ROOT / "docs/native-ready/data/track-editor-trace.json"
        trace = json.loads(path.read_text(encoding="utf-8"))
        planes = {"element": bytearray(901), "terrain": bytearray(901)}
        placements = {1: Placement.BORDER, 3: Placement.SWAPPED, 8: Placement.SWAPPED}
        state = None
        plan = None
        route_status = None
        writes = {}
        seen_syntax = []
        seen_edit_steps = []
        for row in trace["observations"]:
            stage, step = row["stage"], row["step"]
            with self.subTest(stage=stage, step=step):
                for plane, data in planes.items():
                    for index, value in row[plane + "_writes"]:
                        data[index] = value
                    self.assertEqual(hashlib.sha256(data).hexdigest(), row[plane + "_sha256"])
                actual = Track(bytes(planes["element"]), bytes(planes["terrain"]))
                if state is None:
                    state = TrackEditor(actual, name=row["name"])
                if stage == "before-enter" and not row["focus"]:
                    state.selected = row["selected"]
                elif stage == "after-enter" and not row["focus"]:
                    plane = EditPlane.TERRAIN if step in (7, 8) else EditPlane.ELEMENT
                    result = state.enter(plane, (row["x"], row["row"]))
                    self.assertEqual(result, placements.get(step, Placement.WRITTEN))
                    self.assertEqual(state.selected, row["selected"])
                    self.assertEqual(state.last_cell, None if row["last_x"] == 255 else
                                     (row["last_x"], row["last_row"]))
                    if state.last_cell:
                        self.assertEqual(state.old_cell, row["old"])
                    self.assertEqual(state.check_pending, bool(row["pending"]))
                    seen_edit_steps.append(step)
                elif stage == "after-syntax":
                    status = state.check_frame()
                    self.assertEqual(status, row["result"])
                    seen_syntax.append(status)
                elif stage == "route-check":
                    with self.assertRaises(TrackError) as error:
                        compile_route(state.track)
                    route_status = error.exception.code
                    self.assertEqual(route_status, row["result"])
                elif stage == "before-write":
                    plan = state.prepare_save("", row["name"], LegacyExport.EDITOR_CHECKED)
                    self.assertEqual(plan.track_path, row["path"])
                    self.assertEqual(plan.track_bytes, actual.to_bytes())
                elif stage in ("track-write", "score-write"):
                    self.assertEqual(row["result"], 0)
                    writes[stage] = True
                elif stage == "after-save":
                    state.finish_save(plan, track_written=writes["track-write"], score_written=writes["score-write"])
                    self.assertEqual(state.path, row["path"])
                    self.assertEqual(state.name, row["name"])
                    self.assertEqual(state.score_entry & 255, row["score_entry"])
                    order = b"".join(i.to_bytes(2, "little") for i in state.score_order)
                    self.assertEqual(order.hex(), row["score_order"])
                self.assertEqual(state.track, actual)
                self.assertEqual(state.dirty, bool(row["dirty"]))
        self.assertEqual(seen_edit_steps, list(range(1, 10)))
        self.assertEqual(seen_syntax, [0, 0, 0, 12, 13, 14, 0, 0, 0, 0])
        self.assertEqual(route_status, 11)
        for key, raw in (("trk", plan.track_bytes), ("hig", plan.score_bytes)):
            self.assertEqual(trace["saved"][key], {"size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        self.assertNotEqual(trace["saved"]["hig"]["sha256"], trace["previous_score_sha256"])
        trk, hig, complete = trace["score_failure"]
        failed_score = TrackEditor(state.track, dirty=True)
        plan = failed_score.prepare_save("", state.name, LegacyExport.EDITOR_CHECKED)
        self.assertEqual(trk["path"], plan.track_path)
        self.assertEqual(hig["path"], plan.score_path)
        self.assertEqual((trk["result"], hig["result"]), (0, 1))
        failed_score.finish_save(plan, track_written=trk["result"] == 0, score_written=hig["result"] == 0)
        self.assertEqual((failed_score.dirty, failed_score.check_pending, failed_score.path),
                         (bool(complete["dirty"]), bool(complete["pending"]), complete["path"]))

    def test_edit_checks_on_next_frame_even_when_nothing_survives(self):
        state = TrackEditor(make_track(terrains=[(6, 8, 1)]), selected=4)
        self.assertEqual(state.check_frame(), SyntaxStatus.OK)
        self.assertEqual(state.enter(EditPlane.ELEMENT, (6, 8)), Placement.WRITTEN)
        self.assertEqual(state.track.cell(6, 8), (4, 1))
        self.assertTrue(state.dirty)
        self.assertTrue(state.check_pending)
        self.assertEqual(state.check_frame(), SyntaxStatus.WATER)
        self.assertEqual(state.track.cell(6, 8), (0, 1))
        self.assertTrue(state.dirty)
        self.assertIsNone(state.check_frame())
        self.assertEqual(state.enter(EditPlane.ELEMENT, (6, 8)), Placement.SWAPPED)
        self.assertEqual((state.selected, state.old_cell), (0, 4))
        self.assertEqual(state.check_frame(), SyntaxStatus.OK)
        state.break_repeat()
        self.assertEqual(state.enter(EditPlane.ELEMENT, (6, 8)), Placement.WRITTEN)

    def test_swapped_footprint_leaves_markers_until_check(self):
        state = TrackEditor(make_track(), selected=11)
        state.check_frame()
        for cell in ((29, 1), (1, 29)):
            self.assertEqual(state.enter(EditPlane.ELEMENT, cell), Placement.BORDER)
            self.assertFalse(state.dirty)
            self.assertFalse(state.check_pending)
            self.assertIsNone(state.last_cell)
        self.assertEqual(state.enter(EditPlane.ELEMENT, (28, 28)), Placement.WRITTEN)
        state.check_frame()
        self.assertEqual(state.enter(EditPlane.ELEMENT, (28, 28)), Placement.SWAPPED)
        self.assertEqual([state.track.cell(x, y)[0] for x, y in ((29, 28), (28, 29), (29, 29))],
                         [255, 254, 253])
        self.assertEqual(state.check_frame(), SyntaxStatus.OK)
        self.assertEqual(state.track, make_track())

    def test_repeat_memory_is_shared_across_planes_at_dispatch(self):
        track = make_track([(6, 8, 4)], [(6, 8, 1)])
        state = TrackEditor(track, selected=5)
        self.assertEqual(state.enter(EditPlane.ELEMENT, (6, 8)), Placement.WRITTEN)
        state.selected = 6
        self.assertEqual(state.enter(EditPlane.TERRAIN, (6, 8)), Placement.SWAPPED)
        self.assertEqual(state.track.cell(6, 8), (5, 4))
        self.assertEqual((state.selected, state.old_cell), (4, 6))

    def test_export_profiles_and_trailer_preservation(self):
        broken = make_track([(6, 2, 255), (6, 6, 11)])
        extended = make_track([(0, 0, 0xFC)], [(1, 1, 19)])
        edge = make_track([(29, 29, 11)])
        for track in (broken, extended, edge):
            with self.subTest(track=track), self.assertRaises(TrackError):
                self.assertEqual(legacy_export(track, LegacyExport.PRESERVE_RAW), track.to_bytes())
                legacy_export(track, LegacyExport.EDITOR_CHECKED)
        repaired, code = check_editor_syntax(broken)
        self.assertEqual(code, SyntaxStatus.OK)
        self.assertEqual(repaired, make_track())
        self.assertEqual(legacy_export(repaired, LegacyExport.EDITOR_CHECKED), repaired.to_bytes())
        with self.assertRaises(TrackError) as failure:
            legacy_export(repaired, LegacyExport.PLAYABLE)
        self.assertEqual(failure.exception.code, 1)
        with self.assertRaises(TrackError):
            legacy_export(Track(bytes(900), bytes(902)), LegacyExport.PRESERVE_RAW)

    def test_reset_and_save_effects(self):
        state = TrackEditor(make_track([(2, 2, 4)]), name="OLD", selected=4)
        state.enter(EditPlane.ELEMENT, (3, 3))
        before_save = state.track
        plan = state.prepare_save("D:TRACKS", "MY MAP", LegacyExport.EDITOR_CHECKED)
        self.assertEqual((plan.track_path, plan.score_path), ("D:TRACKS\\MY_MAP.trk", "D:TRACKS\\MY_MAP.hig"))
        self.assertEqual(legacy_paths("D:", "T"), ("D:T.trk", "D:T.hig"))
        self.assertEqual(plan.track_bytes, before_save.to_bytes())
        self.assertEqual(len(plan.score_bytes), 364)
        state.finish_save(plan, track_written=False, score_written=None)
        self.assertEqual((state.name, state.path, state.dirty), ("MY_MAP", plan.track_path, True))
        self.assertIsNone(state.score_order)
        state.finish_save(plan, track_written=True, score_written=False)
        self.assertEqual((state.path, state.dirty, state.score_entry), (plan.score_path, False, -1))
        self.assertEqual(state.score_order, tuple(range(7)))
        template = bytes(900) + b"\x99"
        state.reset(template)
        self.assertEqual(state.track.element_plane, bytes(900) + b"\x03")
        self.assertEqual(state.track.terrain_plane, template)
        self.assertEqual((state.name, state.dirty, state.check_pending), ("", True, True))
        self.assertEqual((state.last_cell, state.selected), ((3, 3), 4))
        self.assertEqual(state.score_entry, -1)
        with self.assertRaises(TrackError):
            state.prepare_save("", "AUX", LegacyExport.EDITOR_CHECKED)

    def test_cancelled_dialog_names_and_loaded_cleanup(self):
        state = TrackEditor(make_track(), name="OLD", path="OLD.trk", dirty=True)
        state.cancel_save("D:", "N EW")
        self.assertEqual((state.directory, state.name, state.path), ("D:", "N_EW", "OLD.trk"))
        self.assertTrue(state.dirty)
        state.finish_load(make_track([(2, 2, 255)]), "D:", "OTHER")
        self.assertEqual(state.path, "D:OTHER.trk")
        self.assertFalse(state.dirty)
        self.assertEqual(state.track.cell(2, 2), (255, 0))
        self.assertEqual(state.check_frame(), SyntaxStatus.OK)
        self.assertEqual(state.track.cell(2, 2), (0, 0))
        self.assertFalse(state.dirty)

    def test_locked_syntax_scan_and_second_marker_pass(self):
        assets = Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets"))
        if any(not (assets / name).is_file() for name in ("MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD")):
            self.skipTest("locked MCGA assets unavailable")
        try:
            from tools.native_ready.track.machine import Machine, MAP, MemoryRegion, RoutineCase
            from tools.porting.diffharness.oracle import RoutineAddress
        except ModuleNotFoundError as e:
            if e.name not in {"unicorn", "capstone"}:
                raise
            self.skipTest(f"{e.name} unavailable")
        machine = Machine(assets)
        # This same-segment member has no external far-call witness in code-symbols.json.
        frame = machine.runner.symbols.resolve("trackedit").code_base
        syntax = RoutineAddress("checktracksyntax", 0x1C81C, 0x1C9B4, frame)
        elements = [(3, 2, 4), (5, 2, 5), (9, 3, 11), (10, 3, 255), (9, 4, 254), (10, 4, 253),
                    (19, 5, 255), (1, 28, 4)]
        terrain = [(3, 2, 1), (5, 2, 7), (10, 4, 11), (1, 28, 1)]
        cases = [(terrain, SyntaxStatus.WATER), (terrain[:-1], SyntaxStatus.TERRAIN),
                 (terrain[:2], SyntaxStatus.SLOPE)]
        for tiles, status in cases:
            with self.subTest(status=status):
                source = make_track(elements, tiles)
                with patch.object(machine.runner.symbols, "resolve", return_value=syntax):
                    result = machine.runner.call(RoutineCase(
                        "combined syntax errors", syntax.name, memory=list(machine.input_cells(source)),
                        compare=[MemoryRegion("trk", MAP, 0, 1802)],
                    ))
                cleaned, model_status = check_editor_syntax(source)
                self.assertEqual(result.registers["ax"] & 255, status)
                self.assertEqual(model_status, status)
                self.assertEqual(cleaned.to_bytes(), result.memory["trk"])
                self.assertEqual(cleaned.cell(9, 3)[0], 11 if status == SyntaxStatus.SLOPE else 0)
                self.assertEqual(cleaned.cell(19, 5)[0], 0)


if __name__ == "__main__":
    unittest.main()
