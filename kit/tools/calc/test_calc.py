#!/usr/bin/env python3
"""Unit tests for kit/tools/calc — hand-computed expected values.

Run from the repository root either way:
    python -m unittest kit/tools/calc/test_calc.py
    python kit/tools/calc/test_calc.py

Every expected number below was computed by hand (see comments) from the
same formulas the calculators implement; tolerances are loose enough to
absorb rounding but tight enough to catch sign/formula regressions.
Python 3.10+, stdlib only.
"""

import json
import math
import os
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import current_limit_resistor  # noqa: E402
import led_resistor  # noqa: E402
import rc_filter  # noqa: E402
import trace_width  # noqa: E402
import vias  # noqa: E402
import voltage_divider  # noqa: E402


def run_cli(module, argv):
    """Run a calculator's main(); catches SystemExit from argparse.

    Returns (exit_code, parsed_json_or_empty_dict)."""
    buf = StringIO()
    code = 0
    try:
        with redirect_stdout(buf):
            code = module.main(argv)
    except SystemExit as exc:  # argparse errors call sys.exit(2)
        code = exc.code if isinstance(exc.code, int) else 0
    text = buf.getvalue().strip()
    payload = json.loads(text) if text else {}
    return code, payload


class TestTraceWidth(unittest.TestCase):
    """Hand-computed: I=1 A, dT=10 C, 1 oz external.

    dT^0.44 = 10^0.44 = 2.75423
    A = (1/(0.048*2.75423))^(1/0.725) = (7.56413)^1.37931 = 16.296 mil^2
    t = 35 um = 1.378 mil -> width = 16.296/1.378 = 11.826 mil = 0.3004 mm
    conservative 2*sqrt(16.296) = 8.074 mil = 0.2051 mm (smaller, ignored)
    internal (k=0.024): A = 42.393 mil^2 -> width = 30.764 mil = 0.7814 mm
    R(50 mm, 20 C) = 1.724e-8*0.05/(16.296 mil^2 = 1.05135e-8 m^2) = 0.08200 ohm
    """

    def test_external_width_1a_10c_1oz(self):
        code, out = run_cli(trace_width, ["--current", "1.0", "--copper-oz", "1",
                                          "--temp-rise", "10", "--length", "50"])
        self.assertEqual(code, 0)
        self.assertTrue(out["ok"])
        self.assertAlmostEqual(out["results"]["external"]["width_mm"], 0.3004, delta=0.003)

    def test_internal_width_is_about_double_external(self):
        code, out = run_cli(trace_width, ["--current", "1.0", "--copper-oz", "1",
                                          "--temp-rise", "10", "--length", "50"])
        self.assertAlmostEqual(out["results"]["internal"]["width_mm"], 0.7814, delta=0.008)

    def test_resistance_and_drop(self):
        code, out = run_cli(trace_width, ["--current", "1.0", "--copper-oz", "1",
                                          "--temp-rise", "10", "--length", "50"])
        r = out["results"]["resistance_ohm"]
        self.assertAlmostEqual(r, 0.0820, delta=0.0015)
        self.assertAlmostEqual(out["results"]["voltage_drop_v"], 1.0 * r, delta=1e-6)
        self.assertAlmostEqual(out["results"]["power_w"], 1.0 * r, delta=1e-6)

    def test_conservative_fallback_beats_ipc_at_low_current(self):
        # I=0.05 A: A = (0.05/(0.048*2.75423))^(1/0.725) = (0.37821)^1.37931
        #   = 0.28024 mil^2 -> IPC width 0.2035 mil (absurd); 2*sqrt(A) = 1.059 mil
        code, out = run_cli(trace_width, ["--current", "0.05", "--copper-oz", "1",
                                          "--temp-rise", "10", "--length", "10"])
        res = out["results"]["external"]
        self.assertGreater(res["width_conservative_mil"], res["width_ipc2221_mil"])
        self.assertEqual(res["width_mm"], max(res["width_ipc2221_mm"],
                                              res["width_conservative_mm"]))

    def test_bad_current_fails(self):
        code, out = run_cli(trace_width, ["--current", "0", "--copper-oz", "1",
                                          "--temp-rise", "10"])
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"]["code"], "BAD_CURRENT")


class TestVias(unittest.TestCase):
    """Hand-computed: drill 0.3 mm, plating 25 um, dT 10 C.

    A = pi*0.3*0.025 = 0.0235619 mm^2 = 36.521 mil^2
    I_per_via = 0.048*2.75423*36.521^0.725 = 0.132203*13.5783 = 1.7951 A
    count = ceil(2.0/1.7951) = 2
    R = 1.724e-8*0.0016/2.35619e-8 m^2 = 1.1707 m-ohm
    annular ring = (0.6-0.3)/2 = 0.15 mm
    """

    def test_capacity_count_and_ring(self):
        code, out = run_cli(vias, ["--current", "2.0", "--via-diameter", "0.6",
                                   "--drill", "0.3"])
        self.assertEqual(code, 0)
        res = out["results"]
        self.assertEqual(res["count"], 2)
        self.assertAlmostEqual(res["current_per_via_a"], 1.7951, delta=0.02)
        self.assertAlmostEqual(res["annular_ring_mm"], 0.15, delta=1e-9)

    def test_resistance_per_via(self):
        code, out = run_cli(vias, ["--current", "2.0", "--via-diameter", "0.6",
                                   "--drill", "0.3"])
        self.assertAlmostEqual(out["results"]["resistance_per_via_ohm"] * 1000.0,
                               1.1707, delta=0.03)
        self.assertAlmostEqual(out["results"]["power_w"], 4 * 1.1707e-3, delta=5e-5)

    def test_pad_must_exceed_drill(self):
        code, out = run_cli(vias, ["--current", "2.0", "--via-diameter", "0.3",
                                   "--drill", "0.3"])
        self.assertEqual(code, 1)
        self.assertEqual(out["error"]["code"], "BAD_GEOMETRY")


class TestVoltageDivider(unittest.TestCase):
    """Hand-computed: 5 V, R1=10k, R2=1k.

    Vout = 5*1000/11000 = 0.454545 V; Zout = 10k||1k = 909.0909 ohm
    unloaded I = 5/11000 = 0.454545 mA; P = 25/11000 = 2.27273 mW
    with 1k load: R2||1k = 500 -> Vout = 5*500/10500 = 0.238095 V
    error = (0.454545-0.238095)/0.454545 = 47.619 %
    """

    def test_unloaded(self):
        code, out = run_cli(voltage_divider, ["--vin", "5", "--r1", "10000",
                                              "--r2", "1000"])
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out["results"]["vout_v"], 0.454545, delta=1e-5)
        self.assertAlmostEqual(out["results"]["output_impedance_ohm"], 909.091, delta=0.01)
        # results are JSON-rounded to 6 decimals: 25/11000 = 0.00227273 -> 0.002273
        self.assertAlmostEqual(out["results"]["divider_power_w"], 0.002273, delta=5e-7)

    def test_loaded(self):
        code, out = run_cli(voltage_divider, ["--vin", "5", "--r1", "10000",
                                              "--r2", "1000", "--load", "1000"])
        self.assertAlmostEqual(out["results"]["vout_loaded_v"], 0.238095, delta=1e-5)
        self.assertAlmostEqual(out["results"]["loading_error_pct"], 47.619, delta=0.01)

    def test_bad_resistance_fails(self):
        code, out = run_cli(voltage_divider, ["--vin", "5", "--r1", "0", "--r2", "1000"])
        self.assertEqual(code, 1)
        self.assertEqual(out["error"]["code"], "BAD_RESISTANCE")


class TestRcFilter(unittest.TestCase):
    """Hand-computed: R=1k, C=100 nF.

    fc = 1/(2*pi*1e-4) = 1591.549 Hz; tau = 1e-4 s
    at f = fc:  atten = -10*log10(2) = -3.0103 dB, phase = -45 deg
    at f = 10*fc: atten = -10*log10(101) = -20.0432 dB, phase = -atan(10)
      = -84.2894 deg
    """

    def test_corner_frequency(self):
        code, out = run_cli(rc_filter, ["--r", "1000", "--c", "100e-9"])
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out["results"]["fc_hz"], 1591.5494, delta=0.01)
        self.assertAlmostEqual(out["results"]["tau_s"], 1e-4, delta=1e-12)

    def test_at_corner(self):
        code, out = run_cli(rc_filter, ["--r", "1000", "--c", "100e-9",
                                        "--freq", "1591.5494"])
        self.assertAlmostEqual(out["results"]["attenuation_db"], -3.0103, delta=0.005)
        self.assertAlmostEqual(out["results"]["phase_deg"], -45.0, delta=0.05)

    def test_decade_above_corner(self):
        code, out = run_cli(rc_filter, ["--r", "1000", "--c", "100e-9",
                                        "--freq", "15915.494"])
        self.assertAlmostEqual(out["results"]["attenuation_db"], -20.0432, delta=0.02)
        self.assertAlmostEqual(out["results"]["phase_deg"], -84.2894, delta=0.05)

    def test_bad_c_fails(self):
        code, out = run_cli(rc_filter, ["--r", "1000", "--c", "0"])
        self.assertEqual(code, 1)
        self.assertEqual(out["error"]["code"], "BAD_C")


class TestLedResistor(unittest.TestCase):
    """Hand-computed case A: 5 V, Vf 2.0 V, 20 mA -> R = 3/0.02 = 150 ohm
    (150 is exactly in E96) -> I = 20 mA, P = 0.02^2*150 = 0.0600 W.

    Case B: 5 V, Vf 2.0 V, 23 mA -> R_ideal = 130.4348 ohm; nearest E96
    = 130 -> I = 3/130 = 0.0230769 A, P = 0.0230769^2*130 = 0.069231 W.
    """

    def test_exact_e96_value(self):
        code, out = run_cli(led_resistor, ["--vsupply", "5", "--vf", "2.0",
                                           "--current", "0.02"])
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out["results"]["r_ideal_ohm"], 150.0, delta=1e-6)
        self.assertAlmostEqual(out["results"]["r_e96_ohm"], 150.0, delta=1e-6)
        self.assertAlmostEqual(out["results"]["actual_current_a"], 0.02, delta=1e-9)
        self.assertAlmostEqual(out["results"]["resistor_power_w"], 0.06, delta=1e-6)

    def test_rounding_to_nearest_e96(self):
        code, out = run_cli(led_resistor, ["--vsupply", "5", "--vf", "2.0",
                                           "--current", "0.023"])
        self.assertAlmostEqual(out["results"]["r_ideal_ohm"], 130.4348, delta=1e-3)
        self.assertAlmostEqual(out["results"]["r_e96_ohm"], 130.0, delta=1e-6)
        self.assertAlmostEqual(out["results"]["actual_current_a"], 0.0230769, delta=1e-6)
        self.assertAlmostEqual(out["results"]["resistor_power_w"], 0.069231, delta=1e-5)

    def test_no_headroom_fails(self):
        code, out = run_cli(led_resistor, ["--vsupply", "2.5", "--vf", "3.2",
                                           "--current", "0.01"])
        self.assertEqual(code, 1)
        self.assertEqual(out["error"]["code"], "NO_HEADROOM")

    def test_e96_series_integrity(self):
        # 96 values, strictly increasing, spanning 100..976
        self.assertEqual(len(led_resistor.E96), 96)
        self.assertEqual(min(led_resistor.E96), 100)
        self.assertEqual(max(led_resistor.E96), 976)
        self.assertTrue(all(b > a for a, b in zip(led_resistor.E96, led_resistor.E96[1:])))
        # nearest to 9.53 is 9.53 itself; nearest to 1.0 is 1.00 (100 * 1e-2);
        # nearest to 0.5 is 0.499 (499 in E96), not 0.51 (2% off vs 0.2% off)
        self.assertAlmostEqual(led_resistor.nearest_e96(9.53), 9.53, delta=1e-9)
        self.assertAlmostEqual(led_resistor.nearest_e96(1.0), 1.0, delta=1e-9)
        self.assertAlmostEqual(led_resistor.nearest_e96(0.5), 0.499, delta=1e-9)
        self.assertAlmostEqual(led_resistor.nearest_e96(130.4348), 130.0, delta=1e-9)


class TestCurrentLimitResistor(unittest.TestCase):
    """Hand-computed: Vin 5 V, Vout 3.3 V, 0.5 A.

    R = 1.7/0.5 = 3.4 ohm (E96 contains 340 -> 3.40); P = 1.7*0.5 = 0.85 W
    recommended rating = 1.7 W; actual current with 3.40 = 0.5 A
    """

    def test_basic(self):
        code, out = run_cli(current_limit_resistor, ["--vin", "5", "--vout", "3.3",
                                                     "--current", "0.5"])
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out["results"]["r_ideal_ohm"], 3.4, delta=1e-9)
        self.assertAlmostEqual(out["results"]["r_e96_ohm"], 3.4, delta=1e-9)
        self.assertAlmostEqual(out["results"]["power_w"], 0.85, delta=1e-9)
        self.assertAlmostEqual(out["results"]["recommended_rating_w"], 1.7, delta=1e-9)
        self.assertAlmostEqual(out["results"]["actual_current_a"], 0.5, delta=1e-9)

    def test_e96_rounding_case(self):
        # Vin 9, Vout 5, 2.3 A -> R = 4/2.3 = 1.7391 ohm; nearest E96 = 1.74
        # (174 is in E96; 1.69 has 2.8% error vs 1.74's 0.05%)
        # -> I = 4/1.74 = 2.298851 A; P = 4*2.3 = 9.2 W
        code, out = run_cli(current_limit_resistor, ["--vin", "9", "--vout", "5",
                                                     "--current", "2.3"])
        self.assertAlmostEqual(out["results"]["r_ideal_ohm"], 1.7391, delta=1e-3)
        self.assertAlmostEqual(out["results"]["r_e96_ohm"], 1.74, delta=1e-9)
        self.assertAlmostEqual(out["results"]["actual_current_a"], 2.298851, delta=1e-4)
        self.assertAlmostEqual(out["results"]["power_w"], 9.2, delta=1e-9)

    def test_no_headroom_fails(self):
        code, out = run_cli(current_limit_resistor, ["--vin", "3.3", "--vout", "5",
                                                     "--current", "0.1"])
        self.assertEqual(code, 1)
        self.assertEqual(out["error"]["code"], "NO_HEADROOM")


class TestCliContract(unittest.TestCase):
    """Every calculator honours the CONTRACTS section 6 JSON envelope."""

    MODULES = (trace_width, vias, voltage_divider, rc_filter,
               led_resistor, current_limit_resistor)

    def test_all_ok_payloads_have_the_four_keys(self):
        argvs = {
            trace_width: ["--current", "1.0", "--copper-oz", "1", "--temp-rise", "10"],
            vias: ["--current", "1.0", "--via-diameter", "0.6", "--drill", "0.3"],
            voltage_divider: ["--vin", "5", "--r1", "10000", "--r2", "1000"],
            rc_filter: ["--r", "1000", "--c", "100e-9"],
            led_resistor: ["--vsupply", "5", "--vf", "2.0", "--current", "0.02"],
            current_limit_resistor: ["--vin", "5", "--vout", "3.3", "--current", "0.5"],
        }
        for module, argv in argvs.items():
            code, out = run_cli(module, argv)
            self.assertEqual(code, 0, module.__name__)
            self.assertTrue(out["ok"], module.__name__)
            for key in ("inputs", "results", "notes"):
                self.assertIn(key, out, module.__name__)
            self.assertIsInstance(out["notes"], list)

    def test_error_payloads_have_ok_false_and_exit_1(self):
        for module in self.MODULES:
            code, out = run_cli(module, [])  # required args missing -> argparse exits 2
            self.assertEqual(code, 2, module.__name__)  # argparse SystemExit on missing args
            # bad numeric input -> ok:false with exit 1
            bad = {
                trace_width: ["--current", "-1", "--copper-oz", "1", "--temp-rise", "10"],
                vias: ["--current", "1.0", "--via-diameter", "0.6", "--drill", "0.6"],
                voltage_divider: ["--vin", "5", "--r1", "-5", "--r2", "1000"],
                rc_filter: ["--r", "1000", "--c", "0"],  # 0 parses, rejected as BAD_C
                led_resistor: ["--vsupply", "1", "--vf", "2.0", "--current", "0.02"],
                current_limit_resistor: ["--vin", "3", "--vout", "3.3", "--current", "0.1"],
            }[module]
            code, out = run_cli(module, bad)
            self.assertEqual(code, 1, module.__name__)
            self.assertFalse(out["ok"], module.__name__)
            self.assertIn("error", out, module.__name__)


if __name__ == "__main__":
    unittest.main(verbosity=2)
