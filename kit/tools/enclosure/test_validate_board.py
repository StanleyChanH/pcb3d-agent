#!/usr/bin/env python3
"""Unit tests for validate_board.py (schema pcb3d/board.v1).

Run standalone (no pytest needed, stdlib only):

    python kit/tools/enclosure/test_validate_board.py -v

Covers: valid board, schema/units/thickness, open outline (closed=false),
contract-normal auto-closed ring, self-intersection, hole outside outline,
hole crossing the outline edge (warning), inverted/degenerate bbox, bad
connector edge, connector referencing a missing designator, duplicate
designators, overlay merge (height fix applied + "not applied" warning),
overlay adding a connector for an existing component, overlay designator
mismatch, and the CLI exit codes / JSON shape.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import validate_board as vb  # noqa: E402


def base_board():
    """A contract-clean 30x20 mm board (mirrors examples/enclosure-recipes)."""
    return {
        "schema": "pcb3d/board.v1",
        "units": "mm",
        "source": {
            "eda": "lceda-pro", "version": "4.1.148", "project": "blink",
            "board": "Board1", "exported_at": "2027-01-01T12:00:00Z",
            "step": "hardware/exports/PCB.step",
        },
        "outline": {"closed": True, "points": [[0, 0], [30, 0], [30, 20], [0, 20]], "cutouts": []},
        "thickness": 1.6,
        "mounting_holes": [
            {"designator": "H1", "x": 2.5, "y": 2.5, "d": 3.2, "plated": False},
            {"designator": "H2", "x": 27.5, "y": 17.5, "d": 3.2, "plated": False},
        ],
        "components": [
            {"designator": "J1", "lcsc": "C2765186", "footprint": "USB-C-SMD", "kind": "connector",
             "side": "top", "center": [15.0, 1.4], "rotation": 0,
             "bbox": {"min": [11.0, -0.6], "max": [19.0, 7.0]},
             "height": 3.26, "height_source": "3d-model"},
            {"designator": "SW1", "lcsc": "C318884", "footprint": "BUTTON-4P", "kind": "button",
             "side": "top", "center": [24.0, 15.0], "rotation": 0,
             "bbox": {"min": [22.6, 13.6], "max": [25.4, 16.4]},
             "height": 3.4, "height_source": "property"},
        ],
        "connectors": [
            {"designator": "J1", "type": "usb-c", "edge": "bottom", "center": [15.0, 0.0],
             "size": [9.0, 3.3], "depth": 7.2},
        ],
        "keepouts": [
            {"name": "antenna", "bbox": {"min": [10.0, 12.0], "max": [18.0, 19.0]}},
        ],
    }


def severity_msgs(problems, severity):
    return [p["msg"] for p in problems if p.get("severity") == severity]


class TestValidateBoard(unittest.TestCase):

    # -- clean input --------------------------------------------------------

    def test_valid_board_ok(self):
        problems = vb.validate(base_board())
        self.assertTrue(vb_problems_have_no_errors(problems), str(problems))
        self.assertEqual(problems, [], "a fully contract-clean board must produce zero problems")

    def test_outline_auto_closed_contract_form(self):
        """closed=true with a non-repeated first point is the contract-normal form."""
        board = base_board()
        board["outline"]["points"] = [[0, 0], [30, 0], [30, 20], [0, 20], [0, 0]]  # repeated point form
        problems = vb.validate(board)
        self.assertEqual(problems, [], "explicit repeated-point ring must validate cleanly")

    # -- schema / units / thickness -----------------------------------------

    def test_missing_schema_and_units_error(self):
        board = base_board()
        del board["schema"]
        board["units"] = "mil"
        problems = vb.validate(board)
        self.assertTrue(any("schema" in p["path"] for p in problems if p["severity"] == "error"))
        self.assertTrue(any("units" in p["path"] for p in problems if p["severity"] == "error"))

    def test_thickness_out_of_range_error(self):
        problems = vb.validate({**base_board(), "thickness": 5.0})
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("thickness" in p["path"] for p in problems if p["severity"] == "error"))

    # -- outline -------------------------------------------------------------

    def test_open_outline_flag_false_error(self):
        board = base_board()
        board["outline"]["closed"] = False
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems), "closed=false must fail the gate")
        self.assertTrue(any("outline.closed" in p["path"] for p in problems if p["severity"] == "error"))

    def test_outline_missing_closed_flag_warning(self):
        board = base_board()
        del board["outline"]["closed"]
        problems = vb.validate(board)
        self.assertTrue(vb_problems_have_no_errors(problems), "missing closed flag warns, does not fail")
        self.assertEqual(len(severity_msgs(problems, "warning")), 1)

    def test_self_intersecting_outline_error(self):
        board = base_board()
        board["outline"]["points"] = [[0, 0], [20, 0], [8, 10], [20, 10], [0, 3]]  # bowtie, positive area
        board["mounting_holes"] = []
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("self-intersect" in p["msg"] for p in problems))

    # -- mounting holes ------------------------------------------------------

    def test_hole_outside_outline_error(self):
        board = base_board()
        board["mounting_holes"].append({"designator": "H3", "x": 40.0, "y": 2.5, "d": 3.2, "plated": False})
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("outside the board outline" in p["msg"] for p in problems))

    def test_hole_crossing_edge_is_warning_not_error(self):
        board = base_board()
        board["mounting_holes"] = [{"designator": "H1", "x": 1.0, "y": 10.0, "d": 3.2, "plated": False}]
        problems = vb.validate(board)
        self.assertTrue(vb_problems_have_no_errors(problems))
        self.assertTrue(any("crosses the outline" in p["msg"] for p in problems))

    # -- components / connectors ----------------------------------------------

    def test_bbox_inverted_error(self):
        board = base_board()
        board["components"][1]["bbox"] = {"min": [25.4, 16.4], "max": [22.6, 13.6]}
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("bbox" in p["path"] and p["severity"] == "error" for p in problems))

    def test_bbox_degenerate_error(self):
        board = base_board()
        board["components"][1]["bbox"] = {"min": [22.6, 13.6], "max": [22.6, 16.4]}
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems), "min==max is a degenerate bbox")

    def test_bad_edge_error(self):
        board = base_board()
        board["connectors"][0]["edge"] = "south"
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("edge" in p["path"] and p["severity"] == "error" for p in problems))

    def test_connector_unknown_designator_error(self):
        board = base_board()
        board["connectors"][0]["designator"] = "J99"
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("not in components" in p["msg"] for p in problems))

    def test_duplicate_component_designator_error(self):
        board = base_board()
        board["components"].append(json.loads(json.dumps(board["components"][0])))
        problems = vb.validate(board)
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("duplicate component designator" in p["msg"] for p in problems))

    def test_component_missing_height_source_warning(self):
        board = base_board()
        del board["components"][0]["height_source"]
        problems = vb.validate(board)
        self.assertTrue(vb_problems_have_no_errors(problems))
        self.assertTrue(any("height_source" in p["path"] for p in problems))

    # -- overlay ---------------------------------------------------------------

    def test_overlay_merge_applies_height_fix(self):
        board = base_board()
        board["components"][1]["height"] = 1.0          # bad heuristic in generated board.json
        board["components"][1]["height_source"] = "heuristic"
        overlay = {
            "schema": "pcb3d/board-overlay.v1",
            "components": {"SW1": {"height": 3.4, "height_source": "property"}},
        }
        problems = vb.validate(board, overlay)
        # merged view is valid, but the mismatch must be reported so the agent
        # knows the overlay still has to be absorbed into board.json
        self.assertTrue(vb_problems_have_no_errors(problems), str(problems))
        warnings = severity_msgs(problems, "warning")
        self.assertTrue(any("overlay not applied" in w and "SW1" in w for w in warnings), str(warnings))

    def test_overlay_merge_applied_cleanly(self):
        """When board.json already mirrors the overlay, validation is zero-problem."""
        board = base_board()
        overlay = {
            "schema": "pcb3d/board-overlay.v1",
            "components": {"SW1": {"height": 3.4, "height_source": "property"}},
            "connectors": {"J1": {"size": [9.0, 3.3], "depth": 7.2}},
            "keepouts": [{"name": "antenna", "bbox": {"min": [10.0, 12.0], "max": [18.0, 19.0]}}],
        }
        problems = vb.validate(board, overlay)
        self.assertEqual(problems, [], "applied overlay must not warn: %s" % problems)

    def test_overlay_fixes_bad_edge(self):
        board = base_board()
        board["connectors"][0]["edge"] = "south"        # invalid value in board.json
        overlay = {"schema": "pcb3d/board-overlay.v1", "connectors": {"J1": {"edge": "bottom"}}}
        problems = vb.validate(board, overlay)
        self.assertTrue(vb_problems_have_no_errors(problems), str(problems))
        warnings = severity_msgs(problems, "warning")
        self.assertTrue(any("overlay not applied" in w for w in warnings))

    def test_overlay_adds_connector_for_existing_component(self):
        board = base_board()
        board["components"].append(
            {"designator": "J2", "footprint": "BARREL-5.5", "kind": "connector", "side": "top",
             "center": [2.0, 10.0], "bbox": {"min": [0.0, 7.0], "max": [5.0, 13.0]},
             "height": 5.0, "height_source": "heuristic"})
        overlay = {
            "schema": "pcb3d/board-overlay.v1",
            "connectors": {"J2": {"type": "barrel-5.5x2.1", "edge": "left", "center": [0.0, 10.0],
                                  "size": [6.5, 5.5], "depth": 5.0}},
        }
        problems = vb.validate(board, overlay)
        self.assertEqual(problems, [], "new connector with complete fields must validate clean: %s" % problems)

    def test_overlay_unknown_component_designator_error(self):
        overlay = {"schema": "pcb3d/board-overlay.v1", "components": {"U999": {"height": 2.0}}}
        problems = vb.validate(base_board(), overlay)
        self.assertFalse(vb_problems_have_no_errors(problems))
        self.assertTrue(any("overlay" in p["path"] and p["severity"] == "error" for p in problems))

    def test_overlay_connector_designator_not_in_components_error(self):
        overlay = {"schema": "pcb3d/board-overlay.v1",
                   "connectors": {"X1": {"edge": "left", "center": [0, 10], "size": [4, 4]}}}
        problems = vb.validate(base_board(), overlay)
        self.assertFalse(vb_problems_have_no_errors(problems))

    def test_overlay_bad_schema_warns(self):
        overlay = {"schema": "something/else.v1", "components": {"SW1": {"height": 3.4}}}
        board = base_board()
        board["components"][1]["height"] = 3.4
        problems = vb.validate(board, overlay)
        self.assertTrue(any("overlay schema" in p["msg"] for p in problems))


def vb_problems_have_no_errors(problems):
    return not any(p.get("severity") == "error" for p in problems)


class TestCli(unittest.TestCase):
    """The CLI entry point is exercised in-process: main(argv) returns the exit code and prints JSON."""

    def _run_cli(self, payload, overlay_payload=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            board_path = root / "board.json"
            board_path.write_text(json.dumps(payload), encoding="utf-8")
            argv = [str(board_path)]
            if overlay_payload is not None:
                overlay_path = root / "overlay.json"
                overlay_path.write_text(json.dumps(overlay_payload), encoding="utf-8")
                argv += ["--overlay", str(overlay_path)]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = vb.main(argv)
            return code, buf.getvalue(), str(board_path)

    def test_cli_ok_exit_zero(self):
        code, text, _ = self._run_cli(base_board())
        self.assertEqual(code, 0, text)
        out = json.loads(text)
        self.assertTrue(out["ok"])
        self.assertEqual(out["problems"], [])

    def test_cli_error_exit_one_and_shape(self):
        board = base_board()
        board["connectors"][0]["edge"] = "south"
        code, text, _ = self._run_cli(board)
        self.assertEqual(code, 1)
        out = json.loads(text)
        self.assertFalse(out["ok"])
        for problem in out["problems"]:
            self.assertEqual(set(problem), {"severity", "msg", "path"})

    def test_cli_overlay_flag(self):
        overlay = {"schema": "pcb3d/board-overlay.v1", "components": {"SW1": {"height": 3.4}}}
        code, text, _ = self._run_cli(base_board(), overlay)
        self.assertEqual(code, 0, text)
        out = json.loads(text)
        self.assertTrue(out["ok"])

    def test_cli_missing_file_exit_one(self):
        _, _, board_path = self._run_cli(base_board())
        missing = Path(board_path).with_name("nope.json")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = vb.main([str(missing)])
        self.assertEqual(code, 1)
        out = json.loads(buf.getvalue())
        self.assertFalse(out["ok"])
        self.assertTrue(any("file not found" in p["msg"] for p in out["problems"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
