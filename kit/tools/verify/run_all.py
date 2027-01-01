#!/usr/bin/env python3
"""Run every verification gate for a project and aggregate the result.

Usage: run_all.py --project . --out .pcb3d/evidence/verify-report.json [--profile standard_2layer] [--skip netlist,cpl]

Gates (each writes its own JSON under .pcb3d/evidence/ when --out is given):
  bom | cpl | gerber | netlist | jlc_lint | fab_package | board (board.json schema) | enclosure (mesh+fit when built)

The fab gates (bom, cpl, gerber, netlist, jlc_lint, fab_package) need only the Python standard library.
`board` is stdlib; `enclosure` needs build123d + trimesh (present in the kit's uv environment) and is reported
as ENCLOSURE-DEPS when they are missing. Exit code 0 only when every gate reports ok.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "enclosure"))
from _common import emit, err, load_rules, parse_protel2, profile_limits, read_table  # noqa: E402

import bom_check  # noqa: E402
import cpl_check  # noqa: E402
import fab_package_check  # noqa: E402
import gerber_check  # noqa: E402
import jlc_lint  # noqa: E402
import netlist_check  # noqa: E402

SCHEMA = "pcb3d/verify-report.v1"


def _R(p) -> str:
    """Path argument relative to the current working directory when possible, so evidence files never
    contain machine-specific absolute paths (gates resolve relative paths against the cwd, which stays fixed)."""
    s = str(p)
    if not os.path.isabs(s):
        return s
    try:
        rel = os.path.relpath(s, os.getcwd())
    except ValueError:  # different drives on Windows
        return s
    return rel.replace(os.sep, "/")


def _run(mod, args: list[str]) -> dict:
    """Run a gate's main(argv) capturing its JSON stdout; absolute path arguments are made cwd-relative."""
    args = [_R(a) for a in args]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code = mod.main(args)
        except SystemExit as e:  # argparse errors
            code = e.code if isinstance(e.code, int) else 1
    text = buf.getvalue().strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {"ok": False, "error": {"code": "BAD_OUTPUT", "message": text[-400:] or "gate produced no output"}}
    data["_exit"] = code
    return data


def _load_module(name: str):
    """Import an optional-dependency module; a missing dependency (SystemExit/ImportError) becomes a message, never output."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            return importlib.import_module(name), None
    except (Exception, SystemExit) as e:  # noqa: BLE001
        detail = buf.getvalue().strip()[:200]
        return None, detail or f"{type(e).__name__}: {e}"


def _find(directory: Path, patterns: list[str]) -> Path | None:
    for pat in patterns:
        cands = sorted(p for p in directory.glob(pat) if p.is_file())
        if cands:
            return cands[0]
    return None


def _designators(value: str) -> set[str]:
    return {d for d in re.split(r"[,\s;]+", value or "") if d}


def _cross_check(root: Path, board_json: Path, netlist: Path | None, bom: Path | None, gerber: dict | None) -> dict:
    """Staleness checks across artifacts: every export must describe the same design."""
    problems: list[dict] = []
    board = json.loads(board_json.read_text(encoding="utf-8")) if board_json.exists() else None
    # 1. Gerber outline vs board.json outline (both from the EDA, different exports)
    if board and gerber and gerber.get("board") and board.get("outline", {}).get("points"):
        pts = board["outline"]["points"]
        bw, bh = max(p[0] for p in pts) - min(p[0] for p in pts), max(p[1] for p in pts) - min(p[1] for p in pts)
        gw, gh = gerber["board"]["w_mm"], gerber["board"]["h_mm"]
        if abs(bw - gw) > 0.1 or abs(bh - gh) > 0.1:
            problems.append({"severity": "error", "rule": "X-STALE-GERBER", "msg": f"Gerber outline {gw}×{gh} mm differs from board.json {bw:.3f}×{bh:.3f} mm — one of the exports is stale; re-export both", "data": {"gerber_mm": [gw, gh], "board_json_mm": [round(bw, 3), round(bh, 3)]}})
    # 2. BOM designators ⊆ netlist designators (BOM from an older schematic?)
    if netlist and bom:
        try:
            nl = parse_protel2(netlist.read_bytes().decode("utf-8", "replace"))
            nl_des = {c["designator"] for c in nl["components"]}
            bom_des: set[str] = set()
            for r in read_table(bom):
                for k, v in r.items():
                    if k and k.strip().lower() in ("designator", "designators"):
                        bom_des |= _designators(str(v))
            stale = sorted(bom_des - nl_des)
            if stale:
                problems.append({"severity": "error", "rule": "X-STALE-BOM", "msg": f"BOM designators not in the netlist: {stale} — re-export the BOM", "data": stale})
            in_bom = {c["designator"] for c in nl["components"] if str(c.get("Add into BOM", "")).strip().lower() in ("yes", "true", "1", "")}
            missing = sorted(in_bom - bom_des)
            if missing:
                problems.append({"severity": "error", "rule": "X-BOM-INCOMPLETE", "msg": f"netlist components marked 'Add into BOM' but absent from the BOM: {missing}", "data": missing})
        except Exception as e:  # noqa: BLE001
            problems.append({"severity": "warning", "rule": "X-CHECK-FAILED", "msg": f"BOM/netlist cross-check failed: {type(e).__name__}: {e}"})
    # 3. board.json components ⊆ netlist components (placement export older than the schematic?)
    if board and netlist:
        try:
            nl = parse_protel2(netlist.read_bytes().decode("utf-8", "replace"))
            nl_des = {c["designator"] for c in nl["components"]}
            extra = sorted(c["designator"] for c in board.get("components", []) if c["designator"] not in nl_des)
            if extra:
                problems.append({"severity": "error", "rule": "X-STALE-BOARD", "msg": f"board.json components not in the netlist: {extra} — re-run board-json", "data": extra})
        except Exception as e:  # noqa: BLE001
            problems.append({"severity": "warning", "rule": "X-CHECK-FAILED", "msg": f"board.json/netlist cross-check failed: {type(e).__name__}: {e}"})
    return {"ok": not any(p["severity"] == "error" for p in problems), "checks": ["gerber-outline-vs-board.json", "bom-vs-netlist", "board.json-components-vs-netlist"], "problems": problems}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    ap.add_argument("--out", default=None)
    ap.add_argument("--profile", default=None)
    ap.add_argument("--rules", default=None)
    ap.add_argument("--skip", default="")
    args = ap.parse_args(argv)
    root = Path(args.project).resolve()
    kit = HERE.parent.parent
    rules_path = Path(args.rules) if args.rules else kit / "rules" / "jlc-capabilities.yaml"
    fdm_rules = kit / "rules" / "fdm-defaults.yaml"
    rules = load_rules(rules_path)
    profile = args.profile or rules.get("default_profile") or "standard_2layer"
    if profile not in (rules.get("profiles") or {}) and rules:
        emit(err("BAD_PROFILE", f"unknown profile '{profile}'; known: {sorted(rules.get('profiles') or {})}"), args.out)
        return 1
    evidence = root / ".pcb3d" / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    gates: dict[str, dict] = {}

    fab = root / "hardware" / "fab"
    exports = root / "hardware" / "exports"
    bom = _find(fab, ["*_BOM.xlsx", "*BOM*.xlsx", "*BOM*.csv", "*BOM*.tsv"])
    cpl = _find(fab, ["*_CPL.xlsx", "*CPL*.xlsx", "*CPL*.csv", "*CPL*.tsv"])
    gerber = _find(fab, ["*_Gerber.zip", "*Gerber*.zip", "*.zip"])
    netlist = _find(exports, ["*.net", "*.netlist"])
    board_json = root / "enclosure" / "board.json"
    part_classes = evidence / "part-classes.json"
    drc = evidence / "pcb-drc.json"

    if "bom" not in skip:
        gates["bom"] = _run(bom_check, ["--bom", str(bom), "--rules", str(rules_path), "--out", str(evidence / "bom.json")] + (["--netlist", str(netlist)] if netlist else []) + (["--part-classes", str(part_classes)] if part_classes.exists() else [])) if bom else {"ok": False, "error": {"code": "NO_BOM", "message": "no BOM in hardware/fab"}}
    if "cpl" not in skip:
        gates["cpl"] = _run(cpl_check, ["--cpl", str(cpl), "--bom", str(bom), "--out", str(evidence / "cpl.json")]) if (cpl and bom) else {"ok": False, "error": {"code": "NO_CPL", "message": "no CPL (or BOM) in hardware/fab"}}
    if "gerber" not in skip:
        if gerber:
            cmd = ["--gerber", str(gerber), "--rules", str(rules_path), "--profile", profile, "--out", str(evidence / "gerber.json")]
            if board_json.exists():
                cmd += ["--expect-layers", str(int(json.loads(board_json.read_text(encoding="utf-8")).get("copperLayers", 2)))]
            gates["gerber"] = _run(gerber_check, cmd)
        else:
            gates["gerber"] = {"ok": False, "error": {"code": "NO_GERBER", "message": "no Gerber zip in hardware/fab"}}
    if "netlist" not in skip:
        expect = root / "docs" / "spec-nets.json"
        cmd = ["--netlist", str(netlist), "--out", str(evidence / "netlist.json")] + (["--expect", str(expect)] if expect.exists() else [])
        if netlist:
            gates["netlist"] = _run(netlist_check, cmd)
        else:
            gates["netlist"] = {"ok": False, "error": {"code": "NO_NETLIST", "message": "no netlist in hardware/exports"}}
        if not expect.exists():
            gates["netlist"].setdefault("problems", []).append({"severity": "info", "rule": "NET-NOEXPECT", "msg": "docs/spec-nets.json missing: structural checks only"})
    if "jlc_lint" not in skip:
        if board_json.exists():
            cmd = ["--board-json", str(board_json), "--rules", str(rules_path), "--profile", profile, "--out", str(evidence / "jlc-lint.json")]
            if drc.exists():
                cmd += ["--drc", str(drc)]
            if (evidence / "gerber.json").exists():
                cmd += ["--gerber-report", str(evidence / "gerber.json")]
            gates["jlc_lint"] = _run(jlc_lint, cmd)
        else:
            gates["jlc_lint"] = {"ok": False, "error": {"code": "NO_BOARD", "message": "enclosure/board.json missing — run `lceda board-json` (outline/placement/edge checks need it)"}}
    if "fab_package" not in skip:
        gates["fab_package"] = _run(fab_package_check, ["--fab", str(fab), "--out", str(evidence / "fab-package.json")])
    if "board" not in skip and board_json.exists():
        vb, imp_err = _load_module("validate_board")
        if vb is None:
            gates["board"] = {"ok": False, "error": {"code": "BOARD-IMPORT", "message": imp_err}}
        else:
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    code = vb.main([_R(board_json)])
                data = json.loads(buf.getvalue().strip() or "{}")
                data["_exit"] = code
                gates["board"] = data
            except Exception as e:  # noqa: BLE001
                gates["board"] = {"ok": False, "error": {"code": "BOARD_VALIDATE_FAILED", "message": f"{type(e).__name__}: {e}"}}
    if "enclosure" not in skip:
        manifest = root / "enclosure" / "build" / "manifest.json"
        if manifest.exists():
            cf, cf_err = _load_module("check_fit")
            cm, cm_err = _load_module("check_mesh")
            if cf is None or cm is None:
                gates["enclosure"] = {"ok": False, "error": {"code": "ENCLOSURE-DEPS", "message": f"build123d/trimesh import failed ({cf_err or cm_err}); run via `uv run --project .pcb3d/kit` or `pcb3d verify`"}}
            else:
                m = json.loads(manifest.read_text(encoding="utf-8"))

                def rel(p):
                    # manifest paths are POSIX; old manifests may still carry backslashes from Windows
                    p = str(p).replace("\\", "/")
                    return Path(p) if Path(p).is_absolute() else (root / p)

                stls = [rel(p["file_paths"]["stl"]) for p in m.get("parts", []) if "stl" in p.get("file_paths", {})]
                steps = [rel(p["file_paths"]["step"]) for p in m.get("parts", []) if "step" in p.get("file_paths", {})]
                mesh = _run(cm, [str(s) for s in stls] + ["--manifest", str(manifest), "--rules", str(fdm_rules), "--out", str(root / "enclosure" / "checks" / "mesh.json")]) if stls else {"ok": False, "error": {"code": "NO_STL", "message": "manifest lists no STL files"}}
                board_src = json.loads(board_json.read_text(encoding="utf-8")).get("source", {}) if board_json.exists() else {}
                fit_args = ["--board", str(board_json), "--parts", *[str(s) for s in steps], "--manifest", str(manifest), "--rules", str(fdm_rules), "--out", str(root / "enclosure" / "checks" / "fit.json")]
                if board_src.get("step") and (root / board_src["step"]).exists():
                    fit_args += ["--pcb-step", str(root / board_src["step"])]
                design = root / "enclosure" / "design.yaml"
                if design.exists():
                    fit_args += ["--design", str(design)]
                fit = _run(cf, fit_args) if (steps and board_json.exists()) else {"ok": False, "error": {"code": "NO_FIT_INPUT", "message": "manifest lists no STEP parts or board.json is missing"}}
                gates["enclosure"] = {"ok": bool(mesh.get("ok")) and bool(fit.get("ok")), "mesh": mesh, "fit": fit}
        elif (root / "enclosure" / "design.yaml").exists():
            gates["enclosure"] = {"ok": False, "error": {"code": "NO_BUILD", "message": "enclosure/design.yaml exists but enclosure/build/manifest.json is missing — run build.py"}}

    if "cross_check" not in skip:
        gates["cross_check"] = _cross_check(root, board_json, netlist, bom, gates.get("gerber"))

    failed = [k for k, g in gates.items() if not g.get("ok")]
    summary = {}
    for k, g in gates.items():
        if "error" in g and not g.get("problems"):
            summary[k] = {"ok": False, "problems": [{"severity": "error", "rule": g["error"].get("code"), "msg": g["error"].get("message")}]}
            continue
        probs = [p for p in g.get("problems", []) if p.get("severity") == "error"]
        if k == "enclosure":
            probs += [{"rule": "MESH", "msg": p.get("msg")} for p in (g.get("mesh", {}).get("problems", []) or []) if p.get("severity") == "error"]
            probs += [{"rule": "FIT", "msg": p.get("msg")} for p in (g.get("fit", {}).get("problems", []) or []) if p.get("severity") == "error"]
        summary[k] = {"ok": g.get("ok"), "problems": probs[:5]}
    report = {"schema": SCHEMA, "ok": not failed, "profile": profile, "failed_gates": failed, "gates": sorted(gates), "summary": summary}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        report["out"] = args.out
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
