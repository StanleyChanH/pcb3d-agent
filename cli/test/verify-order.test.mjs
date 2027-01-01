// `pcb3d verify` must honour the stage ordering rule (CONTRACTS §7) when it updates fab-verify.
import test from 'node:test';
import assert from 'node:assert/strict';
import { applyVerifyOutcome, newState, STAGES } from '../lib/state.mjs';

const REPORT_REL = '.pcb3d/evidence/verify-report.json';

function passedThrough(state, stage) {
  const idx = STAGES.indexOf(stage);
  for (let i = 0; i < idx; i++) state.stages[STAGES[i]] = { status: 'passed', evidence: [] };
  return state;
}

test('verify: out-of-order run leaves fab-verify untouched and lists blockers', () => {
  const state = newState('demo'); // everything pending
  const r = applyVerifyOutcome(state, { report: { ok: true, gates: [] }, reportRel: REPORT_REL });
  assert.equal(r.changed, false);
  assert.equal(r.gate.updated, false);
  assert.equal(r.gate.status, 'pending');
  assert.equal(state.stages['fab-verify'].status, 'pending');
  assert.equal(r.gate.blockers[0].stage, 'spec');
});

test('verify: in-order run with ok:true marks fab-verify passed with the report as evidence', () => {
  const state = passedThrough(newState('demo'), 'fab-verify');
  const r = applyVerifyOutcome(state, { report: { ok: true, gates: ['bom'] }, reportRel: REPORT_REL, now: '2027-01-01T00:00:00.000Z' });
  assert.equal(r.changed, true);
  assert.equal(r.gate.status, 'passed');
  assert.equal(r.gate.updated, true);
  assert.equal(r.state.stages['fab-verify'].evidence[0], REPORT_REL);
  assert.equal(r.state.stages['fab-verify'].reason, null);
  assert.equal(r.state.stages['fab-verify'].at, '2027-01-01T00:00:00.000Z');
  // the input state object is not mutated
  assert.equal(state.stages['fab-verify'].status, 'pending');
});

test('verify: ok:false or an unparseable report marks fab-verify failed with a reason', () => {
  const state = passedThrough(newState('demo'), 'fab-verify');
  const bad = applyVerifyOutcome(state, { report: { ok: false, failed_gates: ['gerber'] }, reportRel: REPORT_REL });
  assert.equal(bad.gate.status, 'failed');
  assert.equal(bad.state.stages['fab-verify'].reason, 'verify report says ok:false');

  const broken = applyVerifyOutcome(state, { report: null, parseError: 'Unexpected token <', exitStatus: 1, reportRel: REPORT_REL });
  assert.equal(broken.gate.status, 'failed');
  assert.match(broken.state.stages['fab-verify'].reason, /could not be parsed/);
  assert.deepEqual(broken.state.stages['fab-verify'].evidence, []);

  const missing = applyVerifyOutcome(state, { report: null, exitStatus: 3, reportRel: REPORT_REL });
  assert.match(missing.state.stages['fab-verify'].reason, /exited with code 3/);
});

test('verify: skipped-with-reason earlier stages count as done', () => {
  const state = newState('demo');
  for (const s of STAGES.slice(0, STAGES.indexOf('fab-verify'))) state.stages[s] = { status: 'skipped', reason: 'no enclosure work' };
  const r = applyVerifyOutcome(state, { report: { ok: true }, reportRel: REPORT_REL });
  assert.equal(r.changed, true);
  assert.equal(r.gate.status, 'passed');
});
