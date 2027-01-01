# Print notes — blink enclosure

Two parts, both printed as oriented (Z as modelled). Evidence: `enclosure/checks/mesh.json`,
`enclosure/checks/fit.json`, `enclosure/build/manifest.json`, renders in `enclosure/build/renders/`.

| Part | File | Size (mm) | Volume | Material | Notes |
|---|---|---|---|---|---|
| body | `enclosure/build/body.stl` (STEP: `body.step`) | 35.0 × 25.0 × 14.5 | 4.38 cm³ | PLA (PETG/ASA for outdoor) | open top down on the bed; feet (1 mm) and the USB-C cutout on the bottom face; 4 standoffs with Ø2.5 mm pilots for M3 self-tapping screws |
| lid | `enclosure/build/lid.stl` (STEP: `lid.step`) | 35.0 × 25.0 × 3.6 | 1.69 cm³ | same as body | print with the lip up (flat top face on the bed); 2 mm friction lip, 0.25 mm clearance; "blink" engraved 0.6 mm deep (4 mm text) in the top face — readable when printed at 0.12 mm layers |

## Slicer settings (0.4 mm nozzle, FDM)

| Setting | Value |
|---|---|
| Layer height | 0.2 mm (0.12 mm for the lid text) |
| Perimeters | 3 (walls are 2.0 mm = 5 perimeters — solid) |
| Infill | 15 % gyroid (standoffs/holes get 4 perimeters) |
| Supports | none needed — body: open top up, no overhangs > 45°; lid: lip up |
| Bed adhesion | brim 3 mm on the body (tall thin walls) |
| Heat-set inserts | not used (self-tapping M3 into Ø2.5 mm pilots) |
| Screws | 4 × M3 × 8 mm self-tapping (torque low; pilots are 4.6 mm deep) |

## Fit results (check_fit.py against the real PCB STEP)

| Check | Result |
|---|---|
| Interference PCB ↔ body/lid | 0.0 mm³ |
| Minimum component clearance | 0.675 mm (limit 0.5 mm) |
| Hole alignment | 4/4 mounting holes concentric with their bosses (0.000 mm) |
| Mesh | both parts watertight, consistent winding, positive volume; body Euler number 0 (through-holes and USB-C cutout — expected) |

## Assembly

1. Print body and lid.
2. Place the PCB on the four standoffs (USB-C opening aligned with the bottom-face cutout).
3. Screw 4 × M3 × 8 mm self-tapping screws through the PCB holes into the standoffs.
4. Press the lid on (friction lip); the 2 mm top clearance leaves room for the USB-C receptacle (3.3 mm tall + 2 mm).

Mesh gates: `mesh.json → ok: true`. Slicing check: not run (no slicer CLI on this machine) —
`printability.json` is absent by design; the mesh + fit gates passed.
