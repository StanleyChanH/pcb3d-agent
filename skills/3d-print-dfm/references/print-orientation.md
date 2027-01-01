# Print orientation

Orientation decides whether the part prints at all, how strong it is, and how the inside of
an enclosure turns out. Decide it while writing design.yaml, not at print time — it
constrains boss direction, clip direction, and where supports may exist.

## The five rules

1. **Open side down.** A box body prints with its open face on the bed: the cavity becomes
   the bed surface and needs zero supports. This is non-negotiable —
   **no supports inside the PCB cavity**: support strands fused to boss walls and board-seat
   debris end up under the PCB (and needles in the board seat ruin flatness).
2. **Largest flat face on the bed.** Minimal brim area, minimal z-height, fastest print.
3. **Holes and cylinders vertical where possible.** Printed horizontal holes are ovals with
   sagging top strands; vertical holes are round. This alone decides lid vs body orientation
   for screw bosses.
4. **Loads along Z, not along layers.** Layer interfaces are the weak plane: a boss loaded
   in tension/shear along Z (screw tightened vertically) is fine; a beam bent perpendicular
   to layer lines survives; a clip printed flat peels off at the bed interface. Snap clips
   must bend in the print-Z direction.
5. **No overhang > 45 deg without a chamfer, teardrop, or accepted support.** Supports may
   exist only OUTSIDE the part envelope and only where removal is trivial.

## Per style

| Part | Orientation | Watch out |
|---|---|---|
| box_lid body | open side down: the OPENING faces the bed, so the cavity prints as the underside and needs no supports (parts grow upward from the bed) | bosses print vertically with pilots up — heat-set pilots stay round; feet on the bed face may need a brim if tiny |
| box_lid lid | outer face down, lip up: the lip's inner wall is a small <= 45 deg overhang helped by its lead-in chamfer; screw clearance holes print vertically = round | text embossed on the outer face prints against the bed — consider text on a vertical face instead, or engrave |
| clamshell half | each half prints open-side-down (this is the clamshell's superpower: two support-free prints) | parting line must be on the perimeter; snaps bend along Z |
| open_frame base | base plate flat on bed | standoffs vertical; tall corner rails = overhang check at their base chamfers |
| open_frame rails (if separate) | lying on the longest side | slots become horizontal holes — teardrop if > 10 mm |

## Decision procedure (agent)

1. List candidate orientations (each part usually has 2).
2. Score each: supports needed (inside cavity = disqualifying), overhangs > 45 deg,
   horizontal holes > 10 mm, clip/beam load direction, bed area, z-height.
3. Pick the orientation with zero supports inside the cavity and fewest violations; fix the
   rest by design change (chamfer/teardrop/split), not by tolerance of supports.
4. Record the chosen orientation per part in PRINT.md (print-package.md) — the printer
   operator must not have to guess.
5. If no orientation satisfies rule 1, the design is wrong: go back to
   `enclosure-design` (e.g. split a deep one-piece shell into box_lid).

## Orientation and orientation-sensitive numbers

| Effect | Number |
|---|---|
| XY (bed-parallel) dims | most accurate; use for hole positions |
| Z height | +0.2–0.4 mm error on first layers; put mating faces in XY where possible |
| horizontal roundness | ovals ~+0.2–0.4 small — hole oversize rule exists for this |
| layer shear strength | ~20–50% weaker than bulk in Z (PLA worst when cold) — clips, snap lips, thin cantilevers must not load along layers |
