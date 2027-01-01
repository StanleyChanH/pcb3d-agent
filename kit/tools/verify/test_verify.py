#!/usr/bin/env python3
"""Tests for the fab verification gates (stdlib only).

Run: python -m unittest kit/tools/verify/test_verify.py
Each gate is exercised with a real exported artifact (examples/blink, when present) and with synthetic
"bad" artifacts built in a temp dir to prove the gate rejects them.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bom_check  # noqa: E402
import cpl_check  # noqa: E402
import fab_package_check  # noqa: E402
import gerber_check  # noqa: E402
import jlc_lint  # noqa: E402
import netlist_check  # noqa: E402
import run_all  # noqa: E402
from _common import parse_protel2, parse_rules_fallback, profile_limits, read_table  # noqa: E402

RULES = HERE.parent.parent / "rules" / "jlc-capabilities.yaml"
BLINK = HERE.parent.parent.parent / "examples" / "blink"


def run(mod, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mod.main(list(args))
    return code, json.loads(buf.getvalue())


def rules_of(result):
    return [p["rule"] for p in result.get("problems", []) if p["severity"] == "error"]


def write_utf16_tsv(path: Path, header: str, rows: list[str]):
    lines = [header] + rows
    path.write_bytes("\n".join(lines).encode("utf-16"))


GERBER_HEAD = """G04 EasyEDA Pro test*
%FSLAX45Y45*%
%MOMM*%
%ADD10C,0.254*%
%ADD11C,0.1524*%
%ADD12R,0.8X0.8*%
%ADD13C,0.08*%
G75*
"""
BOTTOM_OK = "G54D10*\nG01X5200000Y6500000D02*\nG01X7900000Y6500000D01*\nM02*\n"


def make_gerber_zip(path: Path, outline: str, top: str, drills: dict[str, str], extra: dict[str, str] | None = None) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Gerber_TopLayer.GTL", GERBER_HEAD + top)
        z.writestr("Gerber_BottomLayer.GBL", GERBER_HEAD + BOTTOM_OK)
        z.writestr("Gerber_TopSolderMaskLayer.GTS", GERBER_HEAD + "G54D12*\nG01X6000000Y6000000D03*\n")
        z.writestr("Gerber_BottomSolderMaskLayer.GBS", GERBER_HEAD)
        z.writestr("Gerber_BoardOutlineLayer.GKO", GERBER_HEAD + outline)
        for name, body in drills.items():
            z.writestr(name, body)
        for name, body in (extra or {}).items():
            z.writestr(name, body)
    return path


CLOSED_OUTLINE = "G54D10*\nG01X5080000Y5080000D02*\nG01X5080000Y7078980D01*\nG01X8079740Y7078980D01*\nG01X8079740Y5080000D01*\nG01X5080000Y5080000D01*\nM02*\n"
OPEN_OUTLINE = "G54D10*\nG01X5080000Y5080000D02*\nG01X5080000Y7078980D01*\nG01X8079740Y7078980D01*\nG01X8079740Y5080000D01*\nM02*\n"
GOOD_TOP = "G54D10*\nG01X5200000Y5200000D02*\nG01X6000000Y5200000D01*\nG54D12*\nG01X6200000Y6000000D03*\nM02*\n"
DRILL_OK = ";TYPE=PLATED\n;EasyEDA Pro\nM48\nMETRIC,LZ,0000.00000\n;Hole size 1 = 0.30000 METRIC\nT01C0.30000\n%\nG05\nG90\nT01\nX55.0Y55.0\nM30\n"
DRILL_TINY = DRILL_OK.replace("0.30000", "0.10000").replace("T01C0.10000", "T01C0.10000")
DRILL_OUTSIDE = DRILL_OK.replace("X55.0Y55.0", "X95.0Y55.0")
DRILL_EDGE = DRILL_OK.replace("X55.0Y55.0", "X50.9Y50.9")


class TestGerber(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_real_blink_package_passes(self):
        zp = BLINK / "hardware" / "fab" / "blink_Gerber.zip"
        if not zp.exists():
            self.skipTest("examples/blink Gerber not present")
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES), "--expect-layers", "2")
        self.assertEqual(code, 0, r["problems"])
        self.assertTrue(r["outline"]["closed"])
        self.assertAlmostEqual(r["board"]["w_mm"], 29.997, places=2)
        self.assertAlmostEqual(r["board"]["h_mm"], 19.99, places=2)
        self.assertEqual(r["min_trace_mm"], 0.254)
        self.assertEqual(len(r["drills"]), 3)
        self.assertFalse([p for p in r["problems"] if p["severity"] == "error"])
        self.assertTrue(any("duplicate" in n or "also present" in n for n in r["notes"]))

    def test_fs_format_and_apertures(self):
        g = gerber_check.parse_gerber(GERBER_HEAD + GOOD_TOP)
        self.assertEqual(g["format"], "4.5")
        self.assertEqual(g["apertures"][10]["size_mm"], 0.254)
        self.assertEqual(g["apertures"][12]["size_mm"], 0.8)
        self.assertEqual(g["min_draw_mm"], 0.254)
        self.assertEqual(len(g["segments"]), 1)
        self.assertEqual(len(g["flashes"]), 1)
        self.assertAlmostEqual(g["segments"][0][2], 60.0)

    def test_inch_units_scaled(self):
        text = "%FSLAX24Y24*%\n%MOIN*%\n%ADD10C,0.010*%\nG54D10*\nG01X1000Y1000D02*\nG01X2000Y1000D01*\n"
        g = gerber_check.parse_gerber(text)
        self.assertAlmostEqual(g["apertures"][10]["size_mm"], 0.254)
        self.assertAlmostEqual(g["segments"][0][2], 5.08)  # X2000 at 2.4 = 0.2 inch

    def test_open_outline_rejected(self):
        zp = make_gerber_zip(self.tmp / "g.zip", OPEN_OUTLINE, GOOD_TOP, {"Drill_PTH_Through.DRL": DRILL_OK})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertEqual(code, 1)
        self.assertIn("GER-OUTLINE-OPEN", rules_of(r))

    def test_good_synthetic_package_passes(self):
        zp = make_gerber_zip(self.tmp / "g.zip", CLOSED_OUTLINE, GOOD_TOP, {"Drill_PTH_Through.DRL": DRILL_OK})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertEqual(code, 0, r["problems"])
        self.assertEqual(rules_of(r), [])

    def test_thin_trace_rejected(self):
        top = GOOD_TOP.replace("G54D10*\nG01X5200000Y5200000D02*\nG01X6000000Y5200000D01*", "G54D13*\nG01X5200000Y5200000D02*\nG01X6000000Y5200000D01*")
        zp = make_gerber_zip(self.tmp / "g.zip", CLOSED_OUTLINE, top, {"Drill_PTH_Through.DRL": DRILL_OK})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertEqual(code, 1)
        self.assertIn("JLC-TRACE", rules_of(r))

    def test_tiny_drill_rejected(self):
        zp = make_gerber_zip(self.tmp / "g.zip", CLOSED_OUTLINE, GOOD_TOP, {"Drill_PTH_Through.DRL": DRILL_TINY})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertIn("JLC-DRILL", rules_of(r))

    def test_drill_outside_and_edge(self):
        zp = make_gerber_zip(self.tmp / "g.zip", CLOSED_OUTLINE, GOOD_TOP, {"Drill_PTH_Through.DRL": DRILL_OUTSIDE})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertIn("GER-DRILL-OUTSIDE", rules_of(r))
        zp = make_gerber_zip(self.tmp / "g2.zip", CLOSED_OUTLINE, GOOD_TOP, {"Drill_PTH_Through.DRL": DRILL_EDGE})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertIn("GER-DRILL-EDGE", rules_of(r))

    def test_copper_outside_and_near_edge(self):
        top = GOOD_TOP + "G54D12*\nG01X5000000Y6000000D03*\n"  # pad centred outside the outline
        zp = make_gerber_zip(self.tmp / "g.zip", CLOSED_OUTLINE, top, {"Drill_PTH_Through.DRL": DRILL_OK})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertIn("GER-COPPER-OUTSIDE", rules_of(r))
        top2 = GOOD_TOP + "G54D12*\nG01X5105000Y6000000D03*\n"  # 0.25 mm to edge, 0.4 radius -> -0.15
        zp = make_gerber_zip(self.tmp / "g2.zip", CLOSED_OUTLINE, top2, {"Drill_PTH_Through.DRL": DRILL_OK})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
        self.assertIn("GER-COPPER-EDGE", rules_of(r))

    def test_layer_mismatch(self):
        zp = make_gerber_zip(self.tmp / "g.zip", CLOSED_OUTLINE, GOOD_TOP, {"Drill_PTH_Through.DRL": DRILL_OK})
        code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES), "--expect-layers", "4")
        self.assertEqual(code, 1)
        self.assertIn("GER-LAYER", rules_of(r))

    def test_excellon_slots_and_tools(self):
        d = gerber_check.parse_excellon(DRILL_OK.replace("X55.0Y55.0", "X55.0Y55.0G85X55.0Y56.0\nX60.0Y60.0"))
        self.assertEqual(d["hits"], 2)
        self.assertEqual(d["slots"], 1)
        self.assertAlmostEqual(d["positions"][0][1], 55.5)  # slot reported at its mid-point
        self.assertTrue(d["plated"])
        self.assertAlmostEqual(d["tools"]["T01"], 0.3)
        self.assertFalse(gerber_check.parse_excellon(DRILL_OK.replace("PLATED", "NON_PLATED"))["plated"])

    def test_annular_ring_from_gerber(self):
        head = GERBER_HEAD + "%ADD14C,0.5*%\n%ADD15C,0.7*%\n"
        # via pad 0.5 mm on both layers with a 0.3 mm drill -> ring 0.10 mm < 0.18 mm
        top = GOOD_TOP + "G54D14*\nG01X5500000Y5500000D03*\nM02*\n"
        bottom = BOTTOM_OK + "G54D14*\nG01X5500000Y5500000D03*\nM02*\n"
        with zipfile.ZipFile(self.tmp / "g.zip", "w") as z:
            z.writestr("Gerber_TopLayer.GTL", head + top)
            z.writestr("Gerber_BottomLayer.GBL", head + bottom)
            z.writestr("Gerber_TopSolderMaskLayer.GTS", GERBER_HEAD)
            z.writestr("Gerber_BottomSolderMaskLayer.GBS", GERBER_HEAD)
            z.writestr("Gerber_BoardOutlineLayer.GKO", GERBER_HEAD + CLOSED_OUTLINE)
            z.writestr("Drill_PTH_Through.DRL", DRILL_OK)
            z.writestr("Drill_PTH_Through_Via.DRL", DRILL_OK)
        code, r = run(gerber_check, "--gerber", str(self.tmp / "g.zip"), "--rules", str(RULES))
        self.assertIn("GER-ANNULAR-RING", rules_of(r))
        self.assertEqual(r["annular_rings"]["count"], 1)  # the same via is listed in both drill files
        self.assertAlmostEqual(r["annular_rings"]["min_mm"], 0.1)
        # 0.7 mm pad -> ring 0.20 mm: above the 0.18 limit, below the 0.25 recommendation (warning only)
        with zipfile.ZipFile(self.tmp / "g2.zip", "w") as z:
            z.writestr("Gerber_TopLayer.GTL", head + top.replace("D14", "D15"))
            z.writestr("Gerber_BottomLayer.GBL", head + bottom.replace("D14", "D15"))
            z.writestr("Gerber_TopSolderMaskLayer.GTS", GERBER_HEAD)
            z.writestr("Gerber_BottomSolderMaskLayer.GBS", GERBER_HEAD)
            z.writestr("Gerber_BoardOutlineLayer.GKO", GERBER_HEAD + CLOSED_OUTLINE)
            z.writestr("Drill_PTH_Through.DRL", DRILL_OK)
        code, r = run(gerber_check, "--gerber", str(self.tmp / "g2.zip"), "--rules", str(RULES))
        self.assertEqual(code, 0, r["problems"])
        self.assertIn("GER-ANNULAR-RING-RECOMMENDED", [p["rule"] for p in r["problems"]])

    def test_bad_zip(self):
        p = self.tmp / "bad.zip"
        p.write_bytes(b"not a zip")
        code, r = run(gerber_check, "--gerber", str(p))
        self.assertEqual(code, 1)
        self.assertEqual(r["error"]["code"], "BAD_ZIP")


BOM_HEADER = "No.\tQuantity\tComment\tDesignator\tFootprint\tValue\tManufacturer Part\tManufacturer\tSupplier Part\tSupplier"


class TestBom(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def _bom(self, rows, name="b.tsv"):
        p = self.tmp / name
        write_utf16_tsv(p, BOM_HEADER, rows)
        return p

    def test_good_rows_with_netlist_classes(self):
        bom = self._bom(["1\t1\tKT-0603R\tD1\tLED\t\tKT-0603R\tKENTO\tC2286\tLCSC", "2\t1\tUSB\tJ1\tUSB-C\t\tTYPE-C\tSH\tC2765186\tLCSC"])
        nl = BLINK / "hardware" / "exports" / "netlist.net"
        if not nl.exists():
            self.skipTest("examples/blink netlist not present")
        code, r = run(bom_check, "--bom", str(bom), "--netlist", str(nl), "--rules", str(RULES))
        self.assertEqual(code, 0)
        self.assertEqual(r["basic"], 1)
        self.assertEqual(r["extended"], 1)
        self.assertEqual(r["class_source"], "netlist")
        self.assertIn("BOM-EXTENDED", [p["rule"] for p in r["problems"]])

    def test_missing_and_pseudo_lcsc(self):
        bom = self._bom(["1\t1\tX\tR1\tR0603\t\t\t\t\t", "2\t1\tY\tR2\tR0603\t\t\t\tC99123\tLCSC"])
        code, r = run(bom_check, "--bom", str(bom), "--rules", str(RULES))
        self.assertEqual(code, 1)
        self.assertIn("BOM-NO-LCSC", rules_of(r))
        self.assertIn("BOM-PSEUDO-LCSC", rules_of(r))
        self.assertIn("BOM-CLASS-UNKNOWN", rules_of(r))

    def test_unknown_class_policy_and_part_classes_map(self):
        bom = self._bom(["1\t1\tX\tR1\tR0603\t\t\t\tC23186\tLCSC"])
        code, r = run(bom_check, "--bom", str(bom), "--rules", str(RULES))
        self.assertIn("BOM-CLASS-UNKNOWN", rules_of(r))
        m = self.tmp / "pc.json"
        m.write_text(json.dumps({"C23186": "Basic"}), encoding="utf-8")
        code, r = run(bom_check, "--bom", str(bom), "--part-classes", str(m), "--rules", str(RULES))
        self.assertEqual(code, 0, r["problems"])
        self.assertEqual(r["basic"], 1)

    def test_class_column_in_bom_wins(self):
        header = BOM_HEADER + "\tJLCPCB Part Class"
        p = self.tmp / "b2.tsv"
        write_utf16_tsv(p, header, ["1\t2\t5.1k\tR1,R2\tR0603\t\t\t\tC23186\tLCSC\tBasic Part"])
        code, r = run(bom_check, "--bom", str(p), "--rules", str(RULES))
        self.assertEqual(code, 0)
        self.assertEqual(r["basic"], 1)
        self.assertEqual(r["class_source"], "bom")

    def test_real_blink_bom(self):
        p = BLINK / "hardware" / "fab" / "blink_BOM.xlsx"
        if not p.exists():
            self.skipTest("examples/blink BOM not present")
        rows = read_table(p)
        self.assertEqual(len(rows), 4)
        code, r = run(bom_check, "--bom", str(p), "--netlist", str(BLINK / "hardware" / "exports" / "netlist.net"), "--rules", str(RULES))
        self.assertEqual(code, 0, r["problems"])
        self.assertEqual((r["basic"], r["extended"]), (3, 1))


class TestCpl(unittest.TestCase):
    def test_missing_designator(self):
        tmp = Path(tempfile.mkdtemp())
        bom = tmp / "bom.tsv"
        cpl = tmp / "cpl.tsv"
        write_utf16_tsv(bom, BOM_HEADER, ["1\t2\t5.1k\tR1,R2\tR0603\t\t\t\tC23186\tLCSC", "2\t1\tLED\tD1\tLED\t\t\t\tC2286\tLCSC"])
        write_utf16_tsv(cpl, "Designator\tMid X\tMid Y\tLayer", ['"R1"\t"1mm"\t"2mm"\t"T"', '"D1"\t"3mm"\t"4mm"\t"B"'])
        code, r = run(cpl_check, "--cpl", str(cpl), "--bom", str(bom))
        self.assertEqual(code, 1)
        self.assertEqual(r["missing_designators"], ["R2"])
        self.assertEqual(r["bottom_side"], ["D1"])


class TestNetlist(unittest.TestCase):
    def test_real_netlist_and_expectation(self):
        nl = BLINK / "hardware" / "exports" / "netlist.net"
        if not nl.exists():
            self.skipTest("examples/blink netlist not present")
        code, r = run(netlist_check, "--netlist", str(nl))
        self.assertEqual(code, 0, r["problems"])
        self.assertEqual(r["components"], 5)
        self.assertEqual(r["nets"], 5)
        exp = Path(tempfile.mkdtemp()) / "spec-nets.json"
        good = {"schema": "pcb3d/spec-nets.v1", "nets": {n: r["net_pins"][n] for n in ("GND", "VBUS")}, "allow_extra_nets": True}
        exp.write_text(json.dumps(good), encoding="utf-8")
        code, r = run(netlist_check, "--netlist", str(nl), "--expect", str(exp))
        self.assertEqual(code, 0, r["problems"])
        bad = {"schema": "pcb3d/spec-nets.v1", "nets": {"GND": ["R1-1"], "VCC": []}}
        exp.write_text(json.dumps(bad), encoding="utf-8")
        code, r = run(netlist_check, "--netlist", str(nl), "--expect", str(exp))
        self.assertEqual(code, 1)
        self.assertIn("NET-MISSING", rules_of(r))
        self.assertIn("NET-PINS", rules_of(r))
        self.assertIn("NET-EXTRA", rules_of(r))

    def test_protel2_parser(self):
        text = "[\nDESIGNATOR\nR1\nFOOTPRINT\nR0603\nPARTTYPE\n5.1k\nJLCPCB Part Class\nBasic Part\nSupplier Part\nC23186\n]\n(\nGND\nR1-1\nD1-2\n)\n"
        nl = parse_protel2(text)
        self.assertEqual(nl["components"][0]["designator"], "R1")
        self.assertEqual(nl["components"][0]["JLCPCB Part Class"], "Basic Part")
        self.assertEqual(nl["nets"]["GND"], [("R1", "1"), ("D1", "2")])

    def test_expect_alias_dot_tokens_and_stub_ok(self):
        tmp = Path(tempfile.mkdtemp())
        nl = tmp / "net.net"
        nl.write_text("[\nDESIGNATOR\nR1\nFOOTPRINT\nR0603\nPARTTYPE\n5.1k\nSupplier Part\nC23186\n]\n[\nDESIGNATOR\nC1\nFOOTPRINT\nC0603\nPARTTYPE\n100n\nSupplier Part\nC1\n]\n[\nDESIGNATOR\nTP1\nFOOTPRINT\nTP\nPARTTYPE\nTP\nSupplier Part\nC2\n]\n(\nGND\nR1-1\nC1-1\n)\n(\nVCC\nR1-2\nC1-2\n)\n(\nTP\nTP1-1\n)\n", encoding="utf-8")
        exp = tmp / "spec-nets.json"
        # `expect` key + dot tokens must be accepted like `nets` + hyphen tokens
        exp.write_text(json.dumps({"schema": "pcb3d/spec-nets.v1", "expect": {"GND": ["R1.1", "C1.1"], "VCC": ["R1.2", "C1.2"], "TP": ["TP1.1"]}, "stub_ok": ["TP1.1"]}), encoding="utf-8")
        code, r = run(netlist_check, "--netlist", str(nl), "--expect", str(exp))
        self.assertEqual(code, 0, r["problems"])
        self.assertEqual(r["dangling_nets"], [])
        self.assertTrue(any(p["rule"] == "NET-STUB" for p in r["problems"]))
        # without the stub declaration the single-pin net is a warning
        exp.write_text(json.dumps({"schema": "pcb3d/spec-nets.v1", "nets": {"GND": ["R1-1", "C1-1"], "VCC": ["R1-2", "C1-2"], "TP": ["TP1-1"]}}), encoding="utf-8")
        code, r = run(netlist_check, "--netlist", str(nl), "--expect", str(exp))
        self.assertEqual(code, 0)  # warning only
        self.assertEqual(r["dangling_nets"], ["TP"])
        # a wrong pin is an error
        exp.write_text(json.dumps({"schema": "pcb3d/spec-nets.v1", "nets": {"GND": ["R1-2"], "VCC": ["R1-1"]}}), encoding="utf-8")
        code, r = run(netlist_check, "--netlist", str(nl), "--expect", str(exp))
        self.assertEqual(code, 1)
        self.assertIn("NET-PINS", rules_of(r))
        self.assertIn("NET-EXTRA", rules_of(r))


def board_json(points, components, holes=(), thickness=1.6, layers=2):
    return {
        "schema": "pcb3d/board.v1",
        "units": "mm",
        "outline": {"closed": True, "points": [list(p) for p in points], "cutouts": []},
        "thickness": thickness,
        "copperLayers": layers,
        "mounting_holes": list(holes),
        "components": list(components),
        "connectors": [],
        "keepouts": [],
    }


class TestJlcLint(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def _write(self, b):
        p = self.tmp / "board.json"
        p.write_text(json.dumps(b), encoding="utf-8")
        return p

    def test_component_outside_hole_edge_thickness(self):
        rect = [(0, 0), (0, 20), (30, 20), (30, 0), (0, 0)]
        comps = [
            {"designator": "R1", "kind": "passive", "bbox": {"min": [28.5, 5], "max": [31.5, 6]}},  # outside
            {"designator": "J1", "kind": "connector", "bbox": {"min": [10, -1], "max": [18, 6]}},  # overhang -> warning
            {"designator": "C1", "kind": "passive", "bbox": {"min": [5, 5], "max": [6, 6]}},
        ]
        holes = [{"designator": "H1", "x": 0.5, "y": 0.5, "d": 3.2}]
        p = self._write(board_json(rect, comps, holes, thickness=1.7))
        code, r = run(jlc_lint, "--board-json", str(p), "--rules", str(RULES))
        self.assertEqual(code, 1)
        errs = {(v["rule"], v.get("data", {}).get("designator")) for v in r["violations"] if v["severity"] == "error"}
        self.assertIn(("JLC-OUTLINE", "R1"), errs)
        self.assertIn(("JLC-HOLE-EDGE", "H1"), errs)
        self.assertTrue(any(v["rule"] == "JLC-THICKNESS" for v in r["violations"]))
        warns = {(v["rule"], v.get("data", {}).get("designator")) for v in r["violations"] if v["severity"] == "warning"}
        self.assertIn(("JLC-OUTLINE", "J1"), warns)

    def test_clean_board_passes(self):
        rect = [(0, 0), (0, 20), (30, 20), (30, 0), (0, 0)]
        comps = [{"designator": "R1", "kind": "passive", "bbox": {"min": [5, 5], "max": [6, 6]}}]
        holes = [{"designator": "H1", "x": 3, "y": 3, "d": 3.2}]
        p = self._write(board_json(rect, comps, holes))
        code, r = run(jlc_lint, "--board-json", str(p), "--rules", str(RULES))
        self.assertEqual(code, 0, r["violations"])
        self.assertEqual(r["violations"], [])

    def test_drc_and_gerber_evidence_failures(self):
        rect = [(0, 0), (0, 20), (30, 20), (30, 0), (0, 0)]
        p = self._write(board_json(rect, []))
        drc = self.tmp / "pcb-drc.json"
        drc.write_text(json.dumps({"state": "failed", "violationCount": 2, "gate": {"passed": False}, "placement": {"componentsOutsideOutline": [{"designator": "U1"}]}}), encoding="utf-8")
        g = self.tmp / "gerber.json"
        g.write_text(json.dumps({"problems": [{"severity": "error", "rule": "JLC-DRILL", "msg": "x"}]}), encoding="utf-8")
        code, r = run(jlc_lint, "--board-json", str(p), "--drc", str(drc), "--gerber-report", str(g), "--rules", str(RULES))
        self.assertEqual(code, 1)
        self.assertEqual(sorted({v["rule"] for v in r["violations"]}), ["DRC-NOT-CLEAN", "GERBER", "JLC-OUTLINE"])

    def test_real_blink_board(self):
        p = BLINK / "enclosure" / "board.json"
        if not p.exists():
            self.skipTest("examples/blink board.json not present")
        code, r = run(jlc_lint, "--board-json", str(p), "--rules", str(RULES), "--drc", str(BLINK / ".pcb3d" / "evidence" / "pcb-drc.json"))
        self.assertEqual(code, 0, r["violations"])
        self.assertEqual([v["rule"] for v in r["violations"]], ["JLC-COPPER-EDGE"])

    def test_profile_limits(self):
        from _common import load_rules

        lim = profile_limits(load_rules(RULES), "standard_2layer")
        self.assertEqual(lim["max_copper_layers"], 2)
        self.assertEqual(lim["min_trace_mm"], 0.1)
        self.assertEqual(lim["max_w_mm"], 670.0)
        self.assertIn(1.6, lim["thickness_mm_options"])

    def test_rules_fallback_parser_without_pyyaml(self):
        """The stdlib Python job of CI has no PyYAML: the fallback reader must yield numbers and lists."""
        rules = parse_rules_fallback(RULES.read_text(encoding="utf-8"))
        self.assertEqual(rules["default_profile"], "standard_2layer")
        self.assertEqual(rules["pseudo_lcsc"]["prefix"], "C99")  # quoted + trailing comment
        self.assertEqual(rules["pseudo_lcsc"]["policy"], "reject")
        self.assertEqual(rules["part_class"]["unknown"]["policy"], "fail-bom-check")
        lim2 = profile_limits(rules, "standard_2layer")
        self.assertEqual(lim2["min_trace_mm"], 0.1)
        self.assertEqual(lim2["min_drill_mm"], 0.15)
        self.assertEqual(lim2["preferred_drill_mm"], 0.2)
        self.assertEqual(lim2["copper_to_edge_mm"], 0.2)  # numeric, not a string with a trailing comment
        self.assertEqual(lim2["max_w_mm"], 670.0)
        self.assertIsInstance(lim2["thickness_mm_options"], list)
        self.assertIn(1.6, lim2["thickness_mm_options"])
        lim4 = profile_limits(rules, "standard_4layer")
        self.assertEqual(lim4["min_trace_mm"], 0.09)
        self.assertEqual(lim4["max_copper_layers"], 32)
        self.assertEqual((rules["profiles"]["standard_2layer"]["min_annular_ring_mm"]), 0.18)
        self.assertEqual((rules["profiles"]["standard_2layer"]["recommended_annular_ring_mm"]), 0.25)
        # sections after `>` block scalars are still parsed
        self.assertIn("advanced", rules["profiles"])
        self.assertEqual(rules["board"]["min_w_mm"], 3.0)

    def test_rules_fallback_runs_gates(self):
        """gerber_check / jlc_lint must work when rules come from the fallback reader."""
        tmp = Path(tempfile.mkdtemp())
        rules = parse_rules_fallback(RULES.read_text(encoding="utf-8"))
        zp = make_gerber_zip(tmp / "g.zip", CLOSED_OUTLINE, GOOD_TOP, {"Drill_PTH_Through.DRL": DRILL_OK})
        import _common

        real = _common.load_rules
        _common.load_rules = lambda path: rules  # type: ignore[assignment]
        try:
            old_g, old_j = gerber_check.load_rules, jlc_lint.load_rules
            gerber_check.load_rules = lambda path: rules  # type: ignore[assignment]
            jlc_lint.load_rules = lambda path: rules  # type: ignore[assignment]
            code, r = run(gerber_check, "--gerber", str(zp), "--rules", str(RULES))
            self.assertEqual(code, 0, r["problems"])
            rect = [(0, 0), (0, 20), (30, 20), (30, 0), (0, 0)]
            comps = [{"designator": "R1", "kind": "passive", "bbox": {"min": [5, 5], "max": [6, 6]}}]
            p = tmp / "board.json"
            p.write_text(json.dumps(board_json(rect, comps, [{"designator": "H1", "x": 3, "y": 3, "d": 3.2}])), encoding="utf-8")
            code, r = run(jlc_lint, "--board-json", str(p), "--rules", str(RULES))
            self.assertEqual(code, 0, r["violations"])
        finally:
            _common.load_rules = real  # type: ignore[assignment]
            gerber_check.load_rules = old_g  # type: ignore[assignment]
            jlc_lint.load_rules = old_j  # type: ignore[assignment]


class TestFabPackage(unittest.TestCase):
    def test_missing_files(self):
        tmp = Path(tempfile.mkdtemp())
        code, r = run(fab_package_check, "--fab", str(tmp))
        self.assertEqual(code, 1)
        self.assertEqual(sorted(r["missing"]), ["bom", "cpl", "gerber"])
        (tmp / "x_Gerber.zip").write_bytes(b"PK")
        (tmp / "x_BOM.xlsx").write_bytes(b"")
        (tmp / "x_CPL.xlsx").write_bytes(b"PK")
        code, r = run(fab_package_check, "--fab", str(tmp))
        self.assertEqual(code, 1)
        self.assertIn("FAB-EMPTY", rules_of(r))


class TestRunAll(unittest.TestCase):
    def test_cross_check_detects_stale_gerber(self):
        tmp = Path(tempfile.mkdtemp())
        bj = tmp / "board.json"
        bj.write_text(json.dumps(board_json([(0, 0), (0, 20), (30, 20), (30, 0), (0, 0)], [])), encoding="utf-8")
        r = run_all._cross_check(tmp, bj, None, None, {"board": {"w_mm": 28.0, "h_mm": 20.0}})
        self.assertIn("X-STALE-GERBER", rules_of(r))
        r = run_all._cross_check(tmp, bj, None, None, {"board": {"w_mm": 30.0, "h_mm": 20.0}})
        self.assertTrue(r["ok"])

    def test_cross_check_bom_vs_netlist(self):
        tmp = Path(tempfile.mkdtemp())
        bj = tmp / "board.json"
        bj.write_text(json.dumps(board_json([(0, 0), (0, 20), (30, 20), (30, 0), (0, 0)], [])), encoding="utf-8")
        nl = tmp / "net.net"
        nl.write_text("[\nDESIGNATOR\nR1\nFOOTPRINT\nR0603\nPARTTYPE\n5.1k\nAdd into BOM\nyes\n]\n(\nGND\nR1-1\n)\n", encoding="utf-8")
        bom = tmp / "bom.tsv"
        write_utf16_tsv(bom, BOM_HEADER, ["1\t1\tX\tR9\tR0603\t\t\t\tC1\tLCSC"])
        r = run_all._cross_check(tmp, bj, nl, bom, None)
        self.assertIn("X-STALE-BOM", rules_of(r))
        self.assertIn("X-BOM-INCOMPLETE", rules_of(r))

    def test_real_blink_project_all_gates_ok(self):
        if not (BLINK / "hardware" / "fab").exists():
            self.skipTest("examples/blink not present")
        out = Path(tempfile.mkdtemp()) / "report.json"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = run_all.main(["--project", str(BLINK), "--out", str(out)])
        rep = json.loads(out.read_text(encoding="utf-8"))
        # build123d/trimesh may be missing in a bare interpreter; the fab gates must still pass
        self.assertEqual([g for g in rep["failed_gates"] if g != "enclosure"], [])
        if rep["failed_gates"]:
            self.assertEqual(rep["failed_gates"], ["enclosure"])
            self.assertEqual(rep["summary"]["enclosure"]["problems"][0]["rule"], "ENCLOSURE-DEPS")
        else:
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
