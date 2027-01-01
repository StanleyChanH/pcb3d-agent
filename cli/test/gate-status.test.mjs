// `pcb3d gate` + `pcb3d status` tests: ordering, evidence existence, skip reasons, output shape.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test, before, after } from 'node:test';
import { makeFakeKitRoot, runCli, initProject } from './helpers.mjs';

let kitRoot;
let dir;

before(() => {
  kitRoot = makeFakeKitRoot();
  dir = initProject(kitRoot, { agents: 'claude-code' });
});
after(() => {
  fs.rmSync(dir, { recursive: true, force: true });
  fs.rmSync(kitRoot, { recursive: true, force: true });
});

const p = (...segs) => path.join(dir, ...segs);

test('gate without a mode fails; unknown stage fails', () => {
  const r1 = runCli(['gate', 'spec'], { cwd: dir });
  assert.equal(r1.status, 1);
  assert.equal(r1.json.error.code, 'MISSING_MODE');

  const r2 = runCli(['gate', 'not-a-stage', '--passed'], { cwd: dir });
  assert.equal(r2.status, 1);
  assert.equal(r2.json.error.code, 'UNKNOWN_STAGE');
  assert.match(r2.json.error.hint, /spec, schematic/);
});

test('gate refuses out-of-order start (schematic before spec)', () => {
  const r = runCli(['gate', 'schematic', '--in-progress'], { cwd: dir });
  assert.equal(r.status, 1);
  assert.equal(r.json.error.code, 'STAGE_OUT_OF_ORDER');
  assert.match(r.json.error.message, /spec=pending/);
});

test('gate refuses --passed when evidence files are missing on disk', () => {
  const r = runCli(['gate', 'spec', '--passed', '--evidence', 'docs/nope.md'], { cwd: dir });
  assert.equal(r.status, 1);
  assert.equal(r.json.error.code, 'EVIDENCE_MISSING');
  assert.match(r.json.error.message, /docs\/nope\.md/);
});

test('gate --skipped requires a reason', () => {
  const r = runCli(['gate', 'spec', '--skipped'], { cwd: dir });
  assert.equal(r.status, 1);
  assert.equal(r.json.error.code, 'REASON_REQUIRED');
});

test('happy path: spec passes with existing evidence, then schematic may start', () => {
  const r = runCli(['gate', 'spec', '--passed', '--evidence', 'docs/spec.md'], { cwd: dir });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.equal(r.json.stage, 'spec');
  assert.equal(r.json.status, 'passed');
  assert.equal(r.json.evidence_ok, true);
  assert.equal(r.json.next, 'schematic');

  const r2 = runCli(['gate', 'schematic', '--in-progress'], { cwd: dir });
  assert.equal(r2.status, 0, r2.stdout + r2.stderr);
  assert.equal(r2.json.status, 'in_progress');
});

test('skipping a stage with a reason unblocks the next stage', () => {
  // finish schematic first (its gate needs evidence on disk)
  fs.writeFileSync(p('.pcb3d', 'evidence', 'sch-drc.json'), '{"ok":true}');
  fs.writeFileSync(p('hardware', 'exports', 'netlist.net'), '* netlist stub');
  const pass = runCli(
    ['gate', 'schematic', '--passed', '--evidence', '.pcb3d/evidence/sch-drc.json', '--evidence', 'hardware/exports/netlist.net'],
    { cwd: dir },
  );
  assert.equal(pass.status, 0, pass.stdout + pass.stderr);

  const r = runCli(['gate', 'schematic-review', '--skipped', '--reason', 'no reviewer available yet'], { cwd: dir });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.equal(r.json.reason, 'no reviewer available yet');

  const r2 = runCli(['gate', 'pcb-placement', '--in-progress'], { cwd: dir });
  assert.equal(r2.status, 0, r2.stdout + r2.stderr);
});

test('skipped-without-reason (simulated) blocks later stages', () => {
  // craft a state where pcb-placement is passed but pcb-routing is skipped without a reason
  const stateFile = p('.pcb3d/state.json');
  const state = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
  state.stages['pcb-placement'] = { status: 'passed' };
  state.stages['pcb-routing'] = { status: 'skipped' };
  fs.writeFileSync(stateFile, JSON.stringify(state, null, 2) + '\n');

  const r = runCli(['gate', 'pcb-drc', '--in-progress'], { cwd: dir });
  assert.equal(r.status, 1);
  assert.equal(r.json.error.code, 'STAGE_OUT_OF_ORDER');
  assert.match(r.json.error.message, /pcb-routing=skipped/);
});

test('status prints the full stage table with evidence_ok and next', () => {
  const r = runCli(['status', '--pretty'], { cwd: dir });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  const out = r.json;
  assert.equal(out.ok, true);
  assert.equal(out.schema, 'pcb3d/state.v1');
  assert.equal(out.stages.length, 12);
  for (const st of out.stages) {
    assert.ok(st.stage, 'stage name present');
    assert.ok(['pending', 'in_progress', 'passed', 'failed', 'blocked', 'skipped'].includes(st.status));
    assert.equal(typeof st.evidence_ok, 'boolean');
    assert.ok(Array.isArray(st.evidence));
    assert.ok(Array.isArray(st.missing_evidence));
  }
  const spec = out.stages.find((s) => s.stage === 'spec');
  assert.equal(spec.status, 'passed');
  assert.equal(spec.evidence_ok, true);
  // `next` must be the first stage that is neither passed nor skipped-with-reason,
  // computed from the on-disk state (earlier tests in this file mutated it).
  const state = JSON.parse(fs.readFileSync(p('.pcb3d/state.json'), 'utf8'));
  const expectedNext = ['spec', 'schematic', 'schematic-review', 'pcb-placement', 'pcb-routing', 'pcb-drc', 'fab-export', 'fab-verify', 'board-interface', 'enclosure-design', 'enclosure-verify', 'print-package']
    .find((s) => {
      const st = state.stages[s] ?? { status: 'pending' };
      return st.status !== 'passed' && !(st.status === 'skipped' && (st.reason ?? '').trim() !== '');
    });
  assert.equal(out.next.stage, expectedNext);
  assert.equal(out.all_stages_done, false);
});

test('status flags evidence_ok:false when evidence is deleted afterwards', () => {
  // move evidence away, check status, restore
  const ev = p('.pcb3d', 'evidence', 'tmp-evidence.json');
  fs.writeFileSync(ev, '{}');
  const stateFile = p('.pcb3d/state.json');
  const state = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
  state.stages['pcb-drc'] = { status: 'passed', evidence: ['.pcb3d/evidence/tmp-evidence.json'] };
  fs.writeFileSync(stateFile, JSON.stringify(state, null, 2) + '\n');

  const ok1 = runCli(['status'], { cwd: dir });
  const st = ok1.json.stages.find((s) => s.stage === 'pcb-drc');
  assert.equal(st.evidence_ok, true);

  fs.rmSync(ev);
  const ok2 = runCli(['status'], { cwd: dir });
  const st2 = ok2.json.stages.find((s) => s.stage === 'pcb-drc');
  assert.equal(st2.evidence_ok, false);
  assert.deepEqual(st2.missing_evidence, ['.pcb3d/evidence/tmp-evidence.json']);
});

test('status/gate outside an initialised project fail with NOT_INITIALISED', () => {
  const empty = fs.mkdtempSync(path.join(path.dirname(dir), 'pcb3d-empty-'));
  try {
    for (const args of [['status'], ['gate', 'spec', '--passed']]) {
      const r = runCli(args, { cwd: empty });
      assert.equal(r.status, 1);
      assert.equal(r.json.error.code, 'NOT_INITIALISED');
    }
  } finally {
    fs.rmSync(empty, { recursive: true, force: true });
  }
});
