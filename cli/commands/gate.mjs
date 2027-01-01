// `pcb3d gate <stage> --passed|--failed|--in-progress|--skipped [--reason TEXT] [--evidence path]…`
// Updates .pcb3d/state.json (docs/CONTRACTS.md §7):
//   - refuses `passed` when any evidence path does not exist on disk
//   - refuses starting/passing a stage out of order (earlier stages must be `passed`,
//     or `skipped` with a recorded reason)
//   - `--skipped` requires --reason
import path from 'node:path';
import { CliError, hasFlag, flagVal, flagList } from '../lib/args.mjs';
import { STAGES, readState, writeState, canStartStage, nextStage, evidenceOk } from '../lib/state.mjs';

const MODES = [
  ['passed', 'passed'],
  ['failed', 'failed'],
  ['in-progress', 'in_progress'],
  ['skipped', 'skipped'],
];

const MODE_USAGE = '--passed | --failed | --in-progress | --skipped';

export function cmdGate(ctx) {
  const { flags, positionals, cwd } = ctx;
  const projectRoot = path.resolve(cwd);
  const state = readState(projectRoot);
  if (!state) {
    throw new CliError('NOT_INITIALISED', 'no .pcb3d/state.json found in the current folder', 'run "pcb3d init --here"');
  }

  const stage = positionals[0];
  if (!stage) {
    throw new CliError('MISSING_STAGE', 'usage: pcb3d gate <stage> ' + MODE_USAGE, `stages: ${STAGES.join(', ')}`);
  }
  if (!STAGES.includes(stage)) {
    throw new CliError('UNKNOWN_STAGE', `unknown stage "${stage}"`, `stages: ${STAGES.join(', ')}`);
  }

  const given = MODES.filter(([f]) => hasFlag(flags, f));
  if (given.length === 0) {
    throw new CliError('MISSING_MODE', `no target status given for stage "${stage}"`, `use exactly one of ${MODE_USAGE}`);
  }
  if (given.length > 1) {
    throw new CliError(
      'AMBIGUOUS_MODE',
      `multiple target statuses given: ${given.map(([f]) => `--${f}`).join(', ')}`,
      `use exactly one of ${MODE_USAGE}`,
    );
  }
  const mode = given[0][1];

  const reason = flagVal(flags, 'reason');
  if (mode === 'skipped' && !(reason ?? '').trim()) {
    throw new CliError(
      'REASON_REQUIRED',
      `skipping stage "${stage}" requires --reason TEXT`,
      'the reason is recorded in .pcb3d/state.json so later stages (and reviewers) know why',
    );
  }

  if (mode === 'in_progress' || mode === 'passed') {
    const check = canStartStage(state, stage);
    if (!check.allowed) {
      const detail = check.blockers
        .map((b) => `${b.stage}=${b.status}${b.reason ? ` (reason: ${b.reason})` : ''}`)
        .join(', ');
      throw new CliError(
        'STAGE_OUT_OF_ORDER',
        `stage "${stage}" cannot be started — earlier stages incomplete: ${detail}`,
        'run "pcb3d status", then pass (or skip with --reason) the earlier stages first',
      );
    }
  }

  const prev = state.stages[stage] ?? {};
  const evidence = hasFlag(flags, 'evidence') ? flagList(flags, 'evidence') : (prev.evidence ?? []);
  if (mode === 'passed') {
    const check = evidenceOk(projectRoot, evidence);
    if (!check.ok) {
      throw new CliError(
        'EVIDENCE_MISSING',
        `stage "${stage}" cannot be passed — evidence files missing on disk: ${check.missing.join(', ')}`,
        'create the evidence files first, or pass existing files with --evidence <path> (repeatable)',
      );
    }
  }

  const st = state.stages[stage] ?? {};
  st.status = mode;
  if (hasFlag(flags, 'evidence')) st.evidence = evidence;
  if (reason !== null) st.reason = reason;
  st.at = new Date().toISOString();
  state.stages[stage] = st;
  writeState(projectRoot, state);

  return {
    ok: true,
    command: 'gate',
    stage,
    status: mode,
    evidence: st.evidence ?? [],
    evidence_ok: evidenceOk(projectRoot, st.evidence ?? []).ok,
    reason: st.reason ?? null,
    at: st.at,
    next: nextStage(state)?.stage ?? null,
  };
}
