// `pcb3d verify [--project .] [--python <exe>]`
// Runs the Python verification suite (docs/CONTRACTS.md §4) via `uv` (shell:false):
//   uv run --project .pcb3d/kit python .pcb3d/kit/tools/verify/run_all.py --project . \
//     --out .pcb3d/evidence/verify-report.json
// `--python <exe>` bypasses uv. Afterwards the `fab-verify` stage is updated automatically
// from the report's `ok`. ENOENT on uv/python produces a helpful typed error.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { CliError } from '../lib/args.mjs';
import { applyVerifyOutcome, readState } from '../lib/state.mjs';
import { toPosix } from '../lib/manifest.mjs';

const REPORT_REL = '.pcb3d/evidence/verify-report.json';
const RUNNER_SCRIPT = '.pcb3d/kit/tools/verify/run_all.py';
const TIMEOUT_MS = 15 * 60 * 1000;

function tail(s, max = 4000) {
  if (!s || !s.trim()) return null;
  return s.length > max ? s.slice(-max) : s;
}

export function cmdVerify(ctx) {
  const { flags, cwd } = ctx;
  const projectRoot = path.resolve(cwd, ctx.positionals[0] ?? '.');
  if (!fs.existsSync(path.join(projectRoot, '.pcb3d', 'project.yaml'))) {
    throw new CliError(
      'NOT_INITIALISED',
      `${toPosix(path.relative(process.cwd(), projectRoot)) || '.'} is not an initialised pcb3d project`,
      'run "pcb3d init --here"',
    );
  }

  const pythonExe = flags.python ? String(flags.python) : null;
  let exe;
  let args;
  if (pythonExe) {
    exe = pythonExe;
    args = [RUNNER_SCRIPT, '--project', '.', '--out', REPORT_REL];
  } else {
    exe = 'uv';
    args = ['run', '--project', '.pcb3d/kit', 'python', RUNNER_SCRIPT, '--project', '.', '--out', REPORT_REL];
  }

  fs.mkdirSync(path.join(projectRoot, '.pcb3d', 'evidence'), { recursive: true });
  const r = spawnSync(exe, args, {
    cwd: projectRoot,
    shell: false, // never through a shell (CONTRACTS §3 note 8)
    encoding: 'utf8',
    timeout: TIMEOUT_MS,
  });

  if (r.error) {
    if (r.error.code === 'ENOENT') {
      throw new CliError(
        pythonExe ? 'PYTHON_NOT_FOUND' : 'UV_NOT_FOUND',
        `"${exe}" was not found on PATH`,
        pythonExe
          ? 'pass the path of an existing Python interpreter, or drop --python to use uv'
          : 'install uv (https://docs.astral.sh/uv/), or bypass uv with --python <exe>',
      );
    }
    throw new CliError('VERIFY_SPAWN_FAILED', `failed to run "${exe}": ${r.error.message}`);
  }

  const reportAbs = path.join(projectRoot, ...REPORT_REL.split('/'));
  let report = null;
  let parseError = null;
  if (fs.existsSync(reportAbs)) {
    try {
      report = JSON.parse(fs.readFileSync(reportAbs, 'utf8'));
    } catch (err) {
      parseError = err.message;
    }
  }

  // Update the fab-verify stage automatically from the report's ok — but only when the stage may
  // start (CONTRACTS §7 ordering): an out-of-order run still produces the report, it just does not
  // move the gate.
  let gate = null;
  try {
    const state = readState(projectRoot);
    if (state) {
      const outcome = applyVerifyOutcome(state, { report, parseError, exitStatus: r.status ?? null, reportRel: REPORT_REL });
      if (outcome.changed) writeState(projectRoot, outcome.state);
      gate = outcome.gate;
    } else {
      gate = { stage: 'fab-verify', status: null, note: 'no state.json — stage not updated' };
    }
  } catch (err) {
    gate = { stage: 'fab-verify', status: null, note: `could not update state: ${err.message}` };
  }

  return {
    ok: report ? report.ok === true : false,
    command: 'verify',
    project: toPosix(path.relative(process.cwd(), projectRoot)) || '.',
    runner: pythonExe ?? 'uv',
    exit_code: r.status ?? null,
    report_path: REPORT_REL,
    report: report ?? null,
    stdout_tail: tail(r.stdout),
    stderr_tail: tail(r.stderr),
    gate,
  };
}
