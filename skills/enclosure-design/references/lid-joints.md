# Lid joints: lip_screw_m3 | lip_snap | plain lip (none)

`design.yaml → lid_joint` selects how the lid stays closed and aligned. The lip is the
stepped ridge on the lid (or body) that enters the mating wall; it takes shear loads off
the screws/snaps and aligns the halves.

```
body wall (section)            lid (section)
   ┌────┐                        ┌──────────┐
   │    │   lip enters here      │ ══╗      │
   │    │◄──── lip_height ──────►│   ║ lip  │
   │    │◄─ lip_clearance each ─►│   ║      │
   └────┘        face             └───╨──────┘
```

## Comparison

| Joint | Hardware | Cycles | Numbers | Use when |
|---|---|---|---|---|
| `lip_screw_m3` | 4x M3 into body bosses (heat-set) | unlimited | `lip_height` 1.5–2.5; `lip_clearance` 0.2–0.3 per face; screw clearance 3.4 | default; serviceable, strong, aligned |
| `lip_snap` | none | limited (PLA) | 2–4 hooks; catch 0.4–0.6; `lip_clearance` 0.1–0.2 per face | tool-free; clamshells and lids without visible screws |
| `none` (plain lip, friction) | none | limited | lip 1.5–2; `lip_clearance` 0.2–0.3 per face | quick prototypes; lids you peel off |

## Numbers that matter

- **Per-face clearance 0.2–0.3 mm** on plain and screwed lips (FDM surfaces + first-layer
  squoutwedge need it; tighter lids jam, looser lids rattle). This is `lip_clearance` — it
  is applied on each face, not as a diameter.
- `lip_height` 2.0 default: enough to resist shear and stop dust; deeper lips print fine but
  add friction on every open.
- Screw bosses for the lid follow mounting.md heat-set/self-tap numbers; place lid screws
  >= 4 mm from corners, never into the lip itself.
- Snaps on lids: hooks on the lid, catches molded inside the body wall (or reverse);
  release notch 0.8–1.2 mm wide for a fingernail; keep 1.6 mm wall minimum around every
  catch.
- Alignment: lips also fix X/Y — do not add pin-and-hole alignment unless tolerance-critical
  (then: 2x d 3.0 pin into d 3.1 hole, loose 0.3).

## Common failures -> fix

| Symptom | Fix |
|---|---|
| lid needs force to close | `lip_clearance` 0.25 -> 0.3; check lip for first-layer flare; chamfer lip entry 0.5 mm |
| lid falls off | friction joint: reduce clearance 0.3 -> 0.2; or move to lip_snap/lip_screw_m3 |
| rattling after screws tightened | lip Clearance too big (0.3+) or lip too short; add a foam pad or reduce clearance |
| corner gap visible | lip corner radii mismatch; keep lip and wall corner radii equal |
| snapped lip | lip thinner than 1.2 mm or corner sharp; thickness >= wall - 0.4, fillet corners |
