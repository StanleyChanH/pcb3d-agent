---
description: Print stage — FDM printability pass, renders and the final print package for the enclosure
argument-hint: [optional printer profile notes]
---

Load the `3d-print-dfm` skill for the `print-package` stage: $ARGUMENTS

1. Run the mesh/printability checks (`.pcb3d/kit/tools/enclosure/check_mesh.py` and the printability gate) on `enclosure/build/*.stl`.
2. Render previews (`tools/enclosure/render.py --views iso,top,front,right`) so the user can see what will be printed.
3. Assemble the print package (STL list, orientation, material, per-part notes) under `enclosure/build/` or `docs/review/print-package.md`.
4. Gate: `pcb3d gate print-package --passed --evidence <files>` — only after the checks pass.
