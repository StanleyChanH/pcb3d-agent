// `pcb3d doctor [--json]` — environment detection.
// Never starts the EDA editor; only inspects PATH and install directories.
import { runDoctor } from '../lib/doctor.mjs';

export function cmdDoctor(ctx) {
  return runDoctor({ cwd: ctx.cwd });
}
