---
trigger: model_decision
globs: ["hardware/**", "enclosure/**", ".pcb3d/**", "docs/review/**", "docs/spec*.md"]
---

# pcb3d evidence rule

When working in or about `hardware/`, `enclosure/`, `.pcb3d/` or `docs/review/`:

- Treat this as evidence-managed territory: a result exists only if a file shows it. Screenshots,
  DRC reports, netlists, check JSON files and review reports under `.pcb3d/evidence/`,
  `enclosure/checks/` and `docs/review/` are the receipts — generate them with the kit tools,
  never fabricate or hand-edit them.
- Before marking any stage `passed` with `pcb3d gate <stage> --passed`, confirm each evidence file
  exists on disk and actually covers the claim (read it; don't assume).
- `ok:true` from an EDA tool call means the code executed — nothing more. Business failure still
  needs `{ok:false}` handling, and design correctness still needs the verify tools in
  `.pcb3d/kit/tools/verify/`.
- When you write review findings, classify them P0 (blocks the gate), P1 (fix before fab) or
  P2 (polish), each citing a file, coordinate or net.
