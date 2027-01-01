# board-overlay.json — corrections that survive regeneration

`enclosure/board.json` is **generated** (`lceda.mjs board-json`) and any hand edit is lost
on the next regeneration. Corrections live in a tiny overlay file that the agent re-applies
after every regeneration:

```
enclosure/
├── board.json              generated; only ever modified to absorb overlay fields
└── board-overlay.json      hand-maintained corrections (schema pcb3d/board-overlay.v1)
```

Only three kinds of correction are allowed, exactly the things the generator cannot know:

1. component height fixes (datasheet lookups for `height_source: "heuristic"` parts),
2. connector fixes (`edge`, `size`, `depth`, `type` — datasheet-driven),
3. keepouts (add/adjust no-material regions).

Anything else (outline, thickness, holes, placement) is fixed **in the EDA**, then
regenerated.

## Schema (pcb3d/board-overlay.v1)

```json
{
  "schema": "pcb3d/board-overlay.v1",
  "components": { "<designator>": { <field>: <value>, ... }, ... },
  "connectors": { "<designator>": { <field>: <value>, ... }, ... },
  "keepouts":   [ { "name": "<name>", "bbox": { "min": [x, y], "max": [x, y] } } ]
}
```

Same shapes as board.json, but keyed by designator. Only the fields you correct are listed;
they override. Any section may be omitted. Worked example:
`examples/enclosure-recipes/board-overlay.example.json`.

| Section | Keyed by | Merge rule |
|---|---|---|
| `components` | `designator` | must exist in board.json (else error); listed fields override |
| `connectors` | `designator` | designator must exist among the components (else error); merges into the existing connector or **adds** one with the given fields |
| `keepouts` | `name` | same `name` replaces the entry, new names are appended |

Unknown fields inside an entry are passed through (ignored by the validator); unknown
top-level sections produce a warning.

## The regeneration loop

```
PCB change
  └─> lceda.mjs export --what step --out hardware/exports        (STEP first)
  └─> lceda.mjs board-json --out enclosure/board.json            (fresh generation)
  └─> apply overlay: copy each overlay field into board.json     (the ONLY hand edit)
  └─> validate_board.py enclosure/board.json --overlay enclosure/board-overlay.json
        ├─ errors          -> real geometry problems, fix at the source
        └─ "overlay not applied" warnings -> board.json is stale, finish applying
  └─> npx pcb3d gate board-interface (only when: zero errors AND zero warnings)
```

The `--overlay` flag merges the overlay into a copy of board.json **before** validating, so
an overlay can rescue an otherwise-invalid generated file (e.g. a bad `edge`). Whenever a
merged field differs from the on-disk board.json value, the validator reports

```
{"severity": "warning",
 "msg": "overlay not applied to board.json: components.SW1.height is 1.0 in board.json but 3.4 in overlay",
 "path": "overlay.components.SW1.height"}
```

so a validation run doubles as a consistency check: zero problems = board.json and overlay
agree and the geometry is sane.

## Worked example

Raw generation of the example board has heuristic heights and a raw USB-C envelope:

- `examples/enclosure-recipes/board.example.json` — `SW1` (button) height `1.0`
  (`heuristic`), `U1` (MCU module) height `2.8` (`heuristic`).
- `examples/enclosure-recipes/board-overlay.example.json` — datasheet corrections:
  `SW1` height `3.4`, `U1` height `2.9`, both `height_source: "property"` (verified from the
  part drawings); `J1` cutout fields restated (already matching, so merge is a no-op);
  antenna keepout restated.

After applying the overlay, validating the pair yields `{"ok": true, "problems": []}`.
Before applying, the same command yields four "overlay not applied" warnings — that is the
signal to finish the merge.

## Rules of thumb

- Keep the overlay minimal: only corrections, one entry per affected designator.
- Set `height_source: "property"` on datasheet-verified heights (contract enum:
  property | 3d-model | heuristic — a verified value counts as a property).
- When a connector datasheet changes your `edge`/`size`/`depth`, also re-read
  connectors-and-edges.md and re-check `clearance_top` interactions.
- Never put placements, outline points or hole positions in the overlay — those are EDA
  facts; fix them where they come from.
