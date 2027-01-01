# Schematic Review — blink

- Reviewer: independent session (did NOT author the design)
- Date: 2027-01-01 (UTC)
- Design under review: `hardware/eda/blink/` (EasyEDA Pro 4.1.148, sch saved 2027-01-01 22:21:29 +0800), exports `hardware/exports/netlist.net` (22:21:34)
- Review scope: schematic
- Related reports: `docs/review/pcb-review.md`

## Termination criteria (written BEFORE the review started)

1. PASS iff: `netlist_check.py` exit 0 with empty `missing_nets` / `unexpected_nets` /
   `pin_mismatches` AND my regenerated read of `sch-drc.json` shows `after.errors === 0`
   AND every remaining warning in it is explicitly triaged (declared stub / datasheet NC /
   spec-declared float) AND every item of `references/schematic-review-checklist.md`
   sections A–H is answered with evidence.
2. FAIL iff any P0 exists (connectivity mismatch, wrong polarity, pseudo LCSC number,
   rail over-stress).
3. BLOCKED iff a required evidence file cannot be produced (spec, spec-nets.json,
   netlist.net, sch-drc.json). None were missing.

## Evidence (files I generated/read myself)

| File | Command that produced it | Result |
|---|---|---|
| `docs/spec.md`, `docs/spec-nets.json` | read | spec v1; 5 nets, `allow_extra_nets: false` |
| `.pcb3d/evidence/sch-drc.json` | read (authored by `lceda.mjs sch drc --out`, session b728fcda) | `after.errors: 0`, `warnings: 1` (CHECKFLOATPIN ×6), `fatal: 0`; zero SHOWDANDLING findings |
| `hardware/exports/netlist.net` | read | Protel2, 5 components, 5 nets, LCSC + JLC class per component |
| netlist gate | `python .pcb3d/kit/tools/verify/netlist_check.py --netlist hardware/exports/netlist.net --expect docs/spec-nets.json` | exit 0, `ok: true`, 5 components / 5 nets, no missing/unexpected/mismatch |
| BOM gate | `python .pcb3d/kit/tools/verify/bom_check.py --bom hardware/fab/blink_BOM.xlsx --netlist hardware/exports/netlist.net --rules .pcb3d/kit/rules/jlc-capabilities.yaml` | exit 0, `ok: true`, 4 rows, `missing_lcsc: []`, `pseudo_lcsc: []`, basic 3 / extended 1 |
| `hardware/exports/blink.pdf` | read (3 pages + BOM page) | schematic sheets + BOM; page 2 is an empty frame (P2, S-004) |
| `hardware/eda/blink/sch/Schematic1/P1.esch2` | parsed (JSON doc stream) | symbol pin attributes: KT-0603R pin 1 = "A", pin 2 = "K"; J1 pins GND/VBUS/SBU2/CC1/Dn2/Dp1/Dn1/Dp2/SBU1/CC2/VBUS/GND/EH/EH |
| `hardware/eda/blink/pcb/PCB1.epcb2` | parsed | `PAD_NET`: D1 pad 2 = GND, pad 1 = LED_A; J1 pads A1B12/A4B9/A5/B5/B4A9/B1A12/13/14(×2); D1 component at (3000, 2550) mil |
| `hardware/fab/blink_BOM.tsv` (UTF-16) | `iconv -f UTF-16 -t UTF-8` | 4 rows match netlist MPN/LCSC/footprint exactly |

Independence note: I did not run or talk to the LCEDA editor; the sch-drc/netlist
evidence is the author's regenerated files (fresh mtimes, internally consistent,
gate results reproduced by my own tool runs).

## Re-derived numbers

| Item | Author claim | My computation (tool + inputs) | Verdict |
|---|---|---|---|
| LED current (typ Vf) | ≈ 3.1 mA (spec power budget) | `(5 − 1.95 V)/1 kΩ = 3.05 mA`; over datasheet Vf 1.8–2.4 V: 2.60–3.20 mA — `led_resistor.py --vsupply 5 --vf 1.95 --current 0.003` suggests E96 1.02 k for exactly 3 mA; chosen 1 kΩ gives 3.05 mA | OK, R3 (≤ 5 mA) met |
| CC sink current | 2 × (5/5.1 k) ≈ 2.0 mA | 5/5100 = 0.980 mA per pin (1.078 mA at max unconfigured VBUS 5.5 V), total 1.96 mA | OK |
| Total VBUS draw | < 6 mA | 3.05 + 1.96 = 5.01 mA | OK |
| R3 dissipation | — (not stated) | 3.05 mA² × 1 kΩ = 9.3 mW vs 100 mW (0603) | OK |
| D1 dissipation | — (not stated) | 3.05 mA × 1.95 V = 5.9 mW vs 40 mW rating | OK |
| Rd window | 5.1 kΩ ±10 % (R2) | C23186 is ±1 % → 5.049–5.151 kΩ, well inside USB-C Rd window | OK |
| Net pin census | spec-nets table | GND 7 pins (J1-A1B12, J1-B1A12, J1-13, J1-14, R1-2, R2-2, D1-2), VBUS 3 (A4B9, B4A9, R3-1), CC1 2, CC2 2, LED_A 2 = 16 pins; netlist matches pin-for-pin; no case-variant duplicate net names | OK |
| D1 polarity | implied by spec block table | symbol: pin 1 = A, pin 2 = K (`P1.esch2`); PCB `PAD_NET`: pad 1 → LED_A (at +0.75 mm, right), pad 2 → GND (−0.75 mm, left) → anode driven from VBUS via R3, cathode to GND | OK (chain symbol→footprint→copper verified) |
| J1 shell/shield | spec "GND on 13/14" | netlist GND includes J1-13, J1-14; PCB maps both front and rear legs to pins 13/14, all on GND | OK |
| Orphan-pin check | — | every netlist J1 pin accounted for; A6/A7/A8/B6/B7/B8 deliberately floating (spec); no other floating pins exist (16 pins = 12 signal + 2 shell pins, front+rear legs shared) | OK |

## Findings

| ID | Severity | Area | Finding | Evidence anchor | Required action |
|---|---|---|---|---|---|
| S-001 | P2 | schematic | Six unconnected pins J1-A6/A7/A8/B6/B7/B8 (`CHECKFLOATPIN`, the only warning; `after.warnings: 1`). These are the USB 2.0 / SBU / TX pins; design uses no data. Warning is declared by spec ("expected and accepted") but no no-connect flags are placed, so the warning will persist in every future DRC | `sch-drc.json` after.findings[0].primitives; `docs/spec.md` Net expectations + D3 | none (accepted, see waiver); optionally place explicit no-connect flags to silence future re-reviews |
| S-002 | P2 | review input | The review brief expected `SHOWDANDLING` single-pin-net warnings in sch-drc.json; there are none. All 5 nets have ≥ 2 pins. Recorded so future reviewers do not re-litigate; `FABRICATION.md` "Known warnings" table is consistent ("none") | `sch-drc.json` (rules list contains only CHECKFLOATPIN); `hardware/fab/FABRICATION.md` | none (record) |
| S-003 | P2 | schematic | No ESD/TVS on VBUS/CC/D± and no decoupling anywhere. Acceptable **for this spec only**: no IC exists to decouple, ESD is explicitly out of scope (spec "Out of scope" + D3), and CC/VBUS carry ≤ 5 mA DC | `netlist.net` (no IC components); `docs/spec.md` D3 | none for this spec; TVS (e.g. VBUS + CC array) becomes P0-required before any data-line or product variant |
| S-004 | P2 | schematic | `blink.pdf` sheet 2 is an empty frame (unused sheet exported) — cosmetic export hygiene | `hardware/exports/blink.pdf` page 2 | delete empty sheet at next export |
| S-005 | P2 | schematic | Author claim in spec power budget uses Vf = 1.95 V ("3.1 mA"); datasheet range is 1.8–2.4 V, so worst case is 3.2 mA — still ≤ 5 mA; numbers rounded inconsistently (3.1 vs my 3.05) but every conclusion holds | `docs/spec.md` Power budget vs KT-0603R Vf 1.8–2.4 V (netlist DESCRIPTION field) | none (record); state worst case 3.2 mA in next spec edit |

No P0 findings. No P1 findings on the schematic.

## Accepted findings / waivers

| ID | Severity | Justification | Accepted by |
|---|---|---|---|
| S-001 | P2 | Data/SBU pins unused by design; spec declares the float acceptable; sink-only USB-C with Rd signature is unaffected | reviewer (this review); spec D3 pre-authorizes |
| S-003 | P2 | ESD/decoupling explicitly out of scope for this demo spec; board has no silicon; a product design must add them (spec D3 already says so) | reviewer (this review); spec pre-authorizes |
| S-002, S-004, S-005 | P2 | Documentation-level; no electrical effect | reviewer (this review) |

## Checklist coverage

- references/schematic-review-checklist.md:
  A ☑ (netlist_check exit 0; spec-nets spot-checked against spec blocks — CC1/CC2/VBUS/GND/LED_A all match; zero SHOWDANDLING to map; no IC rails to check; no case-variant net names)
  B ☑ (re-derived above; regulator N/A — no regulator; bulk/decoupling caps N/A — no IC; input protection waived per S-003)
  C ☑ (N/A — no MCU/reset/straps/I2C/MOSFET; nothing to float)
  D ☑ (N/A for MCU mux; USB D± correctly LEFT UNCONNECTED on a power-only sink; 5 V tolerance trivially met — no 3.3 V silicon)
  E ☑ (LED polarity verified through symbol→footprint→copper chain; no polarized caps, no TVS, no MOSFETs; J1 shell both legs on GND)
  F ☑ (decoupling N/A — no VDD/VSS pairs exist; ESD waived per S-003; no crystal)
  G ☑ (bom_check ok, no missing/pseudo LCSC; R0603 symbol↔footprint↔ordered package match; KT-0603R on LCSC recommended footprint `LED-SMD_L1.6-W0.8-R-RD_KT-0603R`; USB-C 16P on matching 16P footprint; classes 3 Basic + 1 Extended — Extended justified in spec D2 with fee declared in FABRICATION.md; resistors ±1 % E96 values; no capacitors)
  H ☑ (spot checks: (1) "either orientation" → both CC1+CC2 to GND and VBUS on both A4B9/B4A9 verified; (2) "≤ 5 mA LED" → 3.05 mA re-derived; (3) "all parts LCSC-stocked" → part numbers are well-known LCSC C-numbers with matching MPN/footprint in the BOM — **actual stock levels cannot be verified offline; must be confirmed at order time** (bom_check notes the same))

## Verdict

**pass** — netlist_check exits 0 with a pin-for-pin match to `docs/spec-nets.json` (16 pins, 5 nets, no extras under `allow_extra_nets: false`), schematic DRC shows 0 errors with its single warning (CHECKFLOATPIN ×6) explicitly declared by the spec, LED polarity is proven correct end-to-end (A=pin1=LED_A→R3→VBUS, K=pin2=GND), both CC resistors are 5.1 kΩ ±1 % Basic parts on CC1/CC2 to GND, and every re-derived current (3.05 mA LED, 0.98 mA/CC, 5.01 mA total) sits far inside the component ratings. Remaining findings are P2 documentation/polish items with recorded waivers.

Next step: stage gate `pcb-drc` may stand as reviewed in `docs/review/pcb-review.md`; author optionally fixes S-004/S-005 at the next export.

## Round 2 — fix verification

Date: 2027-01-02, same independent reviewer. Scope: verify the author's round-2 fix claims
against regenerated evidence. The schematic itself was NOT touched: `P1.esch2` (2027-01-01
22:21:29), `netlist.net` (22:21:34) and `sch-drc.json` (22:21:31) are byte-for-byte the
round-1 files, so every round-1 schematic conclusion carries over unchanged. Only
`docs/spec.md` (23:56:39) was edited among schematic-scope files.

### Evidence (regenerated/read by me in round 2)

| File / command | Result |
|---|---|
| `python .pcb3d/kit/tools/verify/netlist_check.py --netlist hardware/exports/netlist.net --expect docs/spec-nets.json` | exit 0, `ok: true`, 5 components / 5 nets, no missing/unexpected/mismatch — identical to round 1 |
| `.pcb3d/evidence/netlist.json` (regenerated 23:57:32) | same 16 pins in 5 nets, now records `expectation` path; sorted pin order only |
| `ls --time-style=full-iso` on `hardware/eda/blink/sch/`, `hardware/exports/` | schematic, netlist, sch-drc untouched since round 1 |
| `docs/spec.md` (23:56:39) diff vs round 1 | only the Mechanical-constraints mounting-hole line (round-1 P-006, see pcb-review) changed; power-budget and out-of-scope text unchanged |
| `hardware/exports/blink.pdf` (regenerated 23:48:34) | still 6 pages — the empty sheet 2 from round 1 S-004 is still present |

### Round-1 finding status

| ID | Round-1 severity | Status (round 2) | Evidence |
|---|---|---|---|
| S-001 | P2 | still open / waived (unchanged) — schematic untouched; CHECKFLOATPIN ×6 remain and remain spec-declared | `sch-drc.json` unchanged (22:21:31), `after.warnings: 1` |
| S-002 | P2 | record stands — still zero SHOWDANDLING findings | same file |
| S-003 | P2 | still open / waived (unchanged) — spec "Out of scope" + D3 unchanged | `docs/spec.md` diff |
| S-004 | P2 | still open (not addressed, as the author never claimed it) — PDF regenerated but still 6 pages with the empty sheet | `blink.pdf` page count 6, 340,521 bytes |
| S-005 | P2 | still open (not addressed) — spec power budget still says ≈ 3.1 mA at Vf 1.95 V without the 1.8–2.4 V worst case | `docs/spec.md` line 28 |

No new schematic-scope findings in round 2. The PCB-side fixes (vias, pour, routing) do not
change the schematic netlist, which still matches `docs/spec-nets.json` pin-for-pin.

### Verdict (round 2, supersedes round 1)

**pass** — identical basis as round 1: netlist_check exit 0 against `docs/spec-nets.json`,
0 schematic DRC errors with the single spec-declared warning, polarity chain unchanged.
All round-1 schematic findings remain P2 waived/recorded; S-004/S-005 are still open
polish items for the next export.
