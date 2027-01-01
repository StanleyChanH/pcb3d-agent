// Workflow state (docs/CONTRACTS.md §7): read/write `.pcb3d/state.json`,
// fixed stage order, ordering rules and evidence existence checks.
// Zero dependencies. Node >= 20.

import fs from 'node:fs';
import path from 'node:path';

export const STATE_SCHEMA = 'pcb3d/state.v1';

/** Fixed stage order (CONTRACTS §7) — a stage may only start when every earlier stage is passed or skipped-with-reason. */
export const STAGES = Object.freeze([
  'spec',
  'schematic',
  'schematic-review',
  'pcb-placement',
  'pcb-routing',
  'pcb-drc',
  'fab-export',
  'fab-verify',
  'board-interface',
  'enclosure-design',
  'enclosure-verify',
  'print-package',
]);

export const STATUSES = Object.freeze([
  'pending', 'in_progress', 'passed', 'failed', 'blocked', 'skipped',
]);

export function stateAbsPath(projectRoot) {
  return path.join(projectRoot, '.pcb3d', 'state.json');
}

export function newState(projectName) {
  const stages = {};
  for (const s of STAGES) stages[s] = { status: 'pending' };
  return { schema: STATE_SCHEMA, project: projectName, stages };
}

/** Validate + normalize a parsed state object; preserves unknown extra top-level keys. */
export function normalizeState(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
    throw new Error('.pcb3d/state.json must contain a JSON object');
  }
  if (raw.schema !== STATE_SCHEMA) {
    throw new Error(`state.json schema ${JSON.stringify(raw.schema)} not supported (expected "${STATE_SCHEMA}")`);
  }
  const stagesIn = raw.stages && typeof raw.stages === 'object' && !Array.isArray(raw.stages) ? raw.stages : {};
  const stages = {};
  for (const s of STAGES) {
    const v = stagesIn[s];
    stages[s] = v && typeof v === 'object' && !Array.isArray(v) ? { ...v } : { status: 'pending' };
    if (!STATUSES.includes(stages[s].status)) stages[s].status = 'pending';
  }
  return { ...raw, schema: STATE_SCHEMA, stages };
}

/** Read `.pcb3d/state.json`; returns null when the file does not exist, throws on bad content. */
export function readState(projectRoot) {
  const p = stateAbsPath(projectRoot);
  if (!fs.existsSync(p)) return null;
  return normalizeState(JSON.parse(fs.readFileSync(p, 'utf8')));
}

export function writeState(projectRoot, state) {
  const p = stateAbsPath(projectRoot);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, JSON.stringify(state, null, 2) + '\n');
}

/** Ordering rule (CONTRACTS §7): all earlier stages must be `passed` or `skipped` with a recorded reason. */
export function canStartStage(state, stage) {
  const idx = STAGES.indexOf(stage);
  if (idx === -1) return { allowed: false, unknown: true, blockers: [] };
  const blockers = [];
  for (let i = 0; i < idx; i++) {
    const st = state.stages[STAGES[i]] ?? { status: 'pending' };
    const status = st.status;
    if (status === 'passed') continue;
    if (status === 'skipped' && typeof st.reason === 'string' && st.reason.trim() !== '') continue;
    blockers.push({ stage: STAGES[i], status, reason: st.reason ?? null });
  }
  return { allowed: blockers.length === 0, unknown: false, blockers };
}

/** First actionable stage: not passed, and not skipped-with-reason — matches the gate ordering rule. */
export function nextStage(state) {
  for (const s of STAGES) {
    const st = state.stages[s] ?? { status: 'pending' };
    if (st.status === 'passed') continue;
    if (st.status === 'skipped' && typeof st.reason === 'string' && st.reason.trim() !== '') continue;
    return { stage: s, status: st.status };
  }
  return null;
}

/** Check that every evidence path exists on disk (relative paths resolve against projectRoot). */
export function evidenceOk(projectRoot, evidence) {
  const rels = (evidence ?? []).map((e) => String(e));
  const missing = [];
  for (const rel of rels) {
    if (path.isAbsolute(rel)) {
      if (!fs.existsSync(rel)) missing.push(rel);
      continue;
    }
    const parts = rel.replace(/\\/g, '/').split('/').filter((x) => x !== '' && x !== '.');
    const abs = path.join(projectRoot, ...parts);
    if (!fs.existsSync(abs)) missing.push(rel);
  }
  return { ok: missing.length === 0, missing, evidence: rels };
}

/**
 * Fold a verify run into the fab-verify stage (pure). Honours the stage ordering rule: when an
 * earlier stage is not passed the state is returned unchanged (`changed:false`) and the gate
 * object explains why. `report` is the parsed verify-report.json (or null), `parseError`/`exitStatus`
 * describe why it is missing.
 */
export function applyVerifyOutcome(state, { report, parseError = null, exitStatus = null, reportRel, now = new Date().toISOString() }) {
  const stage = 'fab-verify';
  const order = canStartStage(state, stage);
  if (!order.allowed) {
    return {
      changed: false,
      state,
      gate: { stage, status: state.stages[stage]?.status ?? 'pending', updated: false, note: 'earlier stages not passed — report written, stage not updated', blockers: order.blockers },
    };
  }
  const next = { ...state, stages: { ...state.stages, [stage]: { ...(state.stages[stage] ?? {}) } } };
  const st = next.stages[stage];
  if (report && typeof report.ok === 'boolean') {
    st.status = report.ok ? 'passed' : 'failed';
    st.evidence = [reportRel];
    st.reason = report.ok ? null : 'verify report says ok:false';
  } else {
    st.status = 'failed';
    st.reason = parseError
      ? `verify report could not be parsed (${parseError})`
      : `verify suite exited with code ${exitStatus ?? 'signal'} without a parseable ${reportRel}`;
    if (st.evidence === undefined) st.evidence = [];
  }
  st.at = now;
  return { changed: true, state: next, gate: { stage, status: st.status, at: st.at, reason: st.reason ?? null, updated: true } };
}
