// `pcb3d status` — stage table from .pcb3d/state.json with evidence existence checks
// and the next actionable stage (docs/CONTRACTS.md §7).
import path from 'node:path';
import { CliError } from '../lib/args.mjs';
import { STAGES, readState, evidenceOk, nextStage } from '../lib/state.mjs';

export function cmdStatus(ctx) {
  const projectRoot = path.resolve(ctx.cwd);
  const state = readState(projectRoot);
  if (!state) {
    throw new CliError(
      'NOT_INITIALISED',
      'no .pcb3d/state.json found in the current folder',
      'run "pcb3d init --here" to scaffold a pcb3d project',
    );
  }
  const stages = STAGES.map((s) => {
    const st = state.stages[s] ?? { status: 'pending' };
    const check = evidenceOk(projectRoot, st.evidence ?? []);
    return {
      stage: s,
      status: st.status,
      at: st.at ?? null,
      reason: st.reason ?? null,
      evidence: check.evidence,
      evidence_ok: check.ok,
      missing_evidence: check.missing,
    };
  });
  const next = nextStage(state);
  return {
    ok: true,
    command: 'status',
    project: state.project,
    schema: state.schema,
    stages,
    next: next ? { stage: next.stage, status: next.status } : null,
    all_stages_done: next === null,
  };
}
