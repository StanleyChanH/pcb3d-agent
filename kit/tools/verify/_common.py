"""Shared helpers for pcb3d verify tools (stdlib only).

- read_table(path): rows as list[dict] from .xlsx (zip+XML), UTF-16LE TSV (the EDA's "csv"), or CSV/TSV
- parse_protel2(text): components + nets from a Protel2 netlist
- load_rules(path): YAML (optional PyYAML) — falls back to a tiny subset parser
- emit(result, out): JSON to stdout (+ file)
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
MAX_XML_BYTES = 32 * 1024 * 1024  # a BOM/CPL sheet never comes close


def safe_xml(data: bytes):
    """Parse XML defensively: refuse DTD/entity declarations and oversized inputs (XXE / billion laughs)."""
    if len(data) > MAX_XML_BYTES:
        raise ValueError(f"XML part too large ({len(data)} bytes)")
    head = data[:4096].lower()
    if b"<!doctype" in head or b"<!entity" in head:
        raise ValueError("XML with DTD/entity declarations is not accepted")
    return ET.fromstring(data)


def _col_index(ref: str) -> int:
    n = 0
    for ch in ref:
        if ch.isalpha():
            n = n * 26 + (ord(ch.upper()) - 64)
    return n - 1


def read_xlsx(path: Path) -> list[list[str]]:
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = safe_xml(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        root = safe_xml(z.read("xl/worksheets/sheet1.xml"))
        rows: list[list[str]] = []
        for row in root.iter(f"{{{NS['m']}}}row"):
            cells: dict[int, str] = {}
            for c in row.findall("m:c", NS):
                ref = c.get("r", "")
                idx = _col_index(re.sub(r"\d+", "", ref)) if ref else len(cells)
                t = c.get("t")
                v = c.find("m:v", NS)
                if t == "s" and v is not None:
                    val = shared[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(f"{{{NS['m']}}}t"))
                else:
                    val = v.text if v is not None else ""
                cells[idx] = val
            if cells:
                width = max(cells) + 1
                rows.append([cells.get(i, "") for i in range(width)])
        return rows


def read_text_table(path: Path) -> list[list[str]]:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
    delim = "\t" if "\t" in text.splitlines()[0] else ","
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]


def read_table(path: str | Path) -> list[dict]:
    """First row = header. Returns list of dict rows (header → value)."""
    p = Path(path)
    rows = read_xlsx(p) if p.suffix.lower() in (".xlsx", ".xlsm") else read_text_table(p)
    if not rows:
        return []
    header = [h.strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        d = {header[i]: (r[i] if i < len(r) else "") for i in range(len(header))}
        if any(str(v).strip() for v in d.values()):
            out.append(d)
    return out


def parse_protel2(text: str) -> dict:
    """Protel2 netlist → {components:[{designator, footprint, part, lcsc, part_class}], nets:{name:[(designator,pin)]}}"""
    text = text.replace("\r", "")
    comps: list[dict] = []
    nets: dict[str, list[tuple[str, str]]] = {}
    last_bracket = text.rfind("]")
    comp_section, net_section = text[: last_bracket + 1], text[last_bracket + 1 :]
    for m in re.finditer(r"\[\s*DESIGNATOR\s*\n(\S+)\s*\nFOOTPRINT\s*\n(\S*)\s*\nPARTTYPE\s*\n(\S*)", comp_section):
        block = comp_section[m.start() : comp_section.find("]", m.start())]
        props = {}
        for key in ("Supplier Part", "JLCPCB Part Class", "Manufacturer Part", "Add into BOM", "Comment", "Value"):
            km = re.search(re.escape(key) + r"\s*\n([^\n]*)", block)
            if km:
                props[key] = km.group(1).strip()
        comps.append({"designator": m.group(1), "footprint": m.group(2), "part": m.group(3), **props})
    for nm in re.finditer(r"\(\s*\n\s*([^\s]+)\s*\n(.*?)\n\s*\)", net_section, re.S):
        name = nm.group(1).strip()
        pins = []
        for line in nm.group(2).splitlines():
            toks = line.strip().split()
            if toks and "-" in toks[0]:
                des, _, pin = toks[0].partition("-")
                pins.append((des, pin))
        nets[name] = pins
    return {"components": comps, "nets": nets}


def _strip_comment(line: str) -> str:
    """Drop a YAML `#` comment (a `#` preceded by whitespace, outside quotes)."""
    out: list[str] = []
    quote = None
    prev_ws = True
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            out.append(ch)
            prev_ws = False
            continue
        if ch == "#" and prev_ws:
            break
        out.append(ch)
        prev_ws = ch.isspace()
    return "".join(out).rstrip()


def _parse_scalar(raw: str):
    """YAML scalar subset: quoted strings, inline lists/maps, booleans, null, int, float."""
    v = raw.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [_parse_scalar(x) for x in inner.split(",")] if inner else []
    if v.startswith("{") and v.endswith("}"):
        out = {}
        for part in v[1:-1].split(","):
            if ":" in part:
                k, _, val = part.partition(":")
                out[k.strip().strip("\"'")] = _parse_scalar(val)
        return out
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~", ""):
        return None
    return _num(v)


def parse_rules_fallback(text: str) -> dict:
    """Stdlib-only reader for the machine-readable rule YAML (used when PyYAML is not installed).

    Handles what the rule files use: nested mappings by indentation, scalars with inline comments,
    inline lists `[a, b]` and inline maps `{k: v}`, quoted strings, and `>` / `|` block scalars
    (their text is not kept — the verify gates only read numbers and short strings)."""
    root: dict = {}
    stack: list[tuple[int, dict]] = [(-1, root)]
    block_indent: int | None = None
    for raw in text.splitlines():
        line = _strip_comment(raw)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        if block_indent is not None:
            if indent > block_indent:
                continue
            block_indent = None
        stripped = line.strip()
        if stripped.startswith("- "):
            continue  # sequence items are not consumed by the verify gates
        key, sep, val = stripped.partition(":")
        if not sep:
            continue
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        key = key.strip().strip("\"'")
        val = val.strip()
        if val == "":
            parent[key] = {}
            stack.append((indent, parent[key]))
        elif val in ("|", ">", "|-", ">-", "|+", ">+"):
            parent[key] = ""
            block_indent = indent
        else:
            parent[key] = _parse_scalar(val)
    return root


def load_rules(path: str | Path | None) -> dict:
    if not path or not Path(path).exists():
        return {}
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(text) or {}
    except Exception:
        return parse_rules_fallback(text)


def _num(v: str):
    try:
        return int(v)
    except ValueError:
        try:
            return float(v)
        except ValueError:
            return v


def _flt(v, default=None):
    """Coerce a rule value to float (None when it is not numeric) — guards against hand-edited YAML."""
    if v is None or isinstance(v, bool):
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def profile_limits(rules: dict, profile_name: str) -> dict:
    """Flatten profiles.<name> + board-level bounds of jlc-capabilities.yaml into one dict.

    Keys: min_w_mm, min_h_mm, max_w_mm, max_h_mm, thickness_mm_options (list|None),
    min_trace_mm, min_drill_mm, preferred_drill_mm, copper_to_edge_mm, max_copper_layers.
    Values absent from the rules file are None (check skipped) or a conservative default.
    """
    prof = (rules.get("profiles") or {}).get(profile_name) or {}
    board = rules.get("board") or {}
    pb = prof.get("board") or {}
    cte = prof.get("copper_to_edge") or rules.get("copper_to_edge") or {}
    th_raw = prof.get("thickness_mm_options")
    th = [_flt(t) for t in th_raw if _flt(t) is not None] if isinstance(th_raw, list) else None
    if "2layer" in profile_name:
        max_layers = 2
    elif prof:
        max_layers = 32
    else:
        max_layers = None
    return {
        "min_w_mm": _flt(pb.get("min_w_mm", board.get("min_w_mm")), 3.0),
        "min_h_mm": _flt(pb.get("min_h_mm", board.get("min_h_mm")), 3.0),
        "max_w_mm": _flt(pb.get("max_w_mm", board.get("max_w_mm")), 670.0),
        "max_h_mm": _flt(pb.get("max_h_mm", board.get("max_h_mm")), 600.0),
        "thickness_mm_options": th if th else None,
        "min_trace_mm": _flt(prof.get("min_trace_mm")),
        "min_drill_mm": _flt(prof.get("min_drill_mm")),
        "preferred_drill_mm": _flt(prof.get("preferred_drill_mm")),
        "copper_to_edge_mm": _flt(cte.get("routed_mm"), 0.2),
        "max_copper_layers": max_layers,
        "known": bool(prof),
    }


def normalize_class(value: str) -> str:
    v = (value or "").strip().lower()
    if v.startswith("basic"):
        return "basic"
    if v.startswith("extended"):
        return "extended"
    return ""


def class_map_from_netlist(path: str | Path) -> dict[str, str]:
    """designator/lcsc -> 'basic'|'extended' from the JLCPCB Part Class property of a Protel2 netlist."""
    out: dict[str, str] = {}
    p = Path(path)
    if not p.exists():
        return out
    for c in parse_protel2(p.read_bytes().decode("utf-8", "replace"))["components"]:
        cls = normalize_class(c.get("JLCPCB Part Class", ""))
        if cls:
            out[c["designator"]] = cls
    return out


def emit(result: dict, out: str | None) -> None:
    payload = dict(result)
    if out:
        p = Path(out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        payload["out"] = out
    print(json.dumps(payload, ensure_ascii=False))


def err(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}
