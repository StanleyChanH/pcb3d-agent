---
description: Start or advance the spec stage — fill docs/spec.md (requirements, blocks, interfaces, acceptance criteria)
argument-hint: [product description or refinement]
---

Load the `hw-workflow` skill and follow it for the `spec` stage.

1. Read `docs/spec.md`; if it is still a template, complete every section from the user's input: $ARGUMENTS
2. Requirements must be numbered and testable; list blocks, interfaces, power budget, net expectations and mechanical constraints.
3. Ask the user to confirm the acceptance criteria before closing the stage.
4. When done, run `pcb3d gate spec --passed --evidence docs/spec.md`.
5. Never mark the gate passed without explicit user confirmation of the criteria.
