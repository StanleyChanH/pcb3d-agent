// Low-level runner for the lceda-pro / easyeda-pro CLI. Node ≥ 20, zero dependencies.
// Every function returns the CLI's JSON envelope `{ok, value, logs, durationMs}` or a
// normalised `{ok:false, error:{code, message}}`. Never throws for CLI-level failures.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const EDITIONS = {
  'lceda-pro': { exe: 'lceda-pro', edition: 'cn', label: '嘉立创EDA专业版 (LCEDA Pro)' },
  'easyeda-pro': { exe: 'easyeda-pro', edition: 'intl', label: 'EasyEDA Pro (international)' },
};

const COMMON_DIRS = [
  process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Programs', 'lceda-pro'),
  'C:/Program Files/lceda-pro',
  'C:/Program Files (x86)/lceda-pro',
  'C:/Program Files/EasyEDA-Pro',
  'C:/Program Files (x86)/EasyEDA-Pro',
  'D:/ProgramFiles/lceda-pro',
  'D:/Program Files/lceda-pro',
  '/Applications/lceda-pro.app/Contents/MacOS',
  '/Applications/EasyEDA-Pro.app/Contents/MacOS',
  '/usr/bin',
  '/usr/local/bin',
  '/opt/lceda-pro',
  '/opt/easyeda-pro',
].filter(Boolean);

function exeName() {
  return process.platform === 'win32' ? '.exe' : '';
}

function trySpawn(exe, args, opts = {}) {
  const r = spawnSync(exe, args, {
    encoding: 'utf8',
    shell: false,
    windowsHide: true,
    timeout: opts.timeout ?? 60_000,
    maxBuffer: 256 * 1024 * 1024,
    input: opts.input,
    env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
  });
  return r;
}

function parseEnvelope(text) {
  if (!text) return null;
  // The CLI prints one JSON document; be tolerant to leading whitespace/BOM and trailing newlines.
  const cleaned = text.replace(/^\uFEFF/, '').trim();
  const start = cleaned.indexOf('{');
  if (start < 0) return null;
  try {
    return JSON.parse(cleaned.slice(start));
  } catch {
    // Some outputs are multi-line JSON; try progressively from the first brace.
    for (let end = cleaned.length; end > start; end--) {
      if (cleaned[end - 1] !== '}') continue;
      try {
        return JSON.parse(cleaned.slice(start, end));
      } catch {
        /* keep scanning */
      }
    }
    return null;
  }
}

/**
 * Detect the EDA executable. Order: LCEDA_EXE env → PATH (lceda-pro, easyeda-pro) → common dirs.
 * Returns { exe, edition, label, source } or null.
 */
export function detectExe() {
  const env = process.env.LCEDA_EXE;
  if (env) {
    const base = path.basename(env, exeName()).toLowerCase();
    const meta = EDITIONS[base] || { edition: 'unknown', label: base };
    if (fs.existsSync(env)) return { exe: env, ...meta, source: 'env' };
    const r = trySpawn(env, ['--help'], { timeout: 15_000 });
    if (r.status === 0 || (r.stdout || '').includes('Usage')) return { exe: env, ...meta, source: 'env' };
  }
  for (const name of Object.keys(EDITIONS)) {
    const r = trySpawn(name, ['--help'], { timeout: 15_000 });
    if (!r.error && r.status === 0 && /Usage|open|invoke/i.test(r.stdout || '')) {
      return { exe: name, ...EDITIONS[name], source: 'path' };
    }
  }
  for (const dir of COMMON_DIRS) {
    for (const name of Object.keys(EDITIONS)) {
      const cand = path.join(dir, name + exeName());
      if (fs.existsSync(cand)) return { exe: cand, ...EDITIONS[name], source: 'common-dir' };
    }
  }
  return null;
}

/** Parse the version string from `--help` output (first line, e.g. "JLCEDA Pro 4.1.148.7025a4ca"). */
export function parseVersion(helpText) {
  const m = (helpText || '').match(/(\d+\.\d+\.\d+(?:\.\w+)?)/);
  return m ? m[1] : null;
}

/** Minimum client version that has the CLI bridge (per official docs). */
export const MIN_VERSION = [4, 1, 70];
export function versionOk(ver) {
  if (!ver) return null;
  const a = ver.split('.').map((x) => parseInt(x, 10));
  for (let i = 0; i < 3; i++) {
    if (a[i] > MIN_VERSION[i]) return true;
    if (a[i] < MIN_VERSION[i]) return false;
  }
  return true;
}

/**
 * Run one CLI command. `args` excludes the executable. Options: timeout (ms), input (stdin).
 * Returns the envelope; on transport failure returns {ok:false, error:{code:'CLI_UNAVAILABLE', message}}.
 */
export function lceda(exe, args, opts = {}) {
  const r = trySpawn(exe, args, { timeout: opts.timeout ?? 120_000, input: opts.input });
  if (r.error) {
    const code = r.error.code === 'ENOENT' ? 'CLI_UNAVAILABLE' : 'CLI_SPAWN_ERROR';
    return { ok: false, error: { code, message: `${code}: ${r.error.message} (${exe})` } };
  }
  if (r.status === null && r.signal) {
    return { ok: false, error: { code: 'CLI_TIMEOUT', message: `CLI killed by ${r.signal} after ${opts.timeout ?? 120_000} ms` } };
  }
  const env = parseEnvelope(r.stdout);
  if (env) return env;
  const errText = (r.stderr || '').trim();
  return {
    ok: false,
    error: {
      code: 'CLI_NO_JSON',
      message: `CLI exited ${r.status} without a JSON envelope. stdout=${(r.stdout || '').slice(0, 400)} stderr=${errText.slice(0, 400)}`,
    },
  };
}

/** `lceda-pro --help` → { version, helpText } */
export function help(exe) {
  const r = trySpawn(exe, ['--help'], { timeout: 20_000 });
  return { version: parseVersion(r.stdout || ''), helpText: r.stdout || '', status: r.status };
}

/** `doc api` wrappers (offline, no session needed). */
export function docApi(exe, { className, methodName, search }) {
  const args = ['doc', 'api'];
  if (search) args.push('--search', search);
  if (className) args.push('--class-name', className);
  if (methodName) args.push('--method-name', methodName);
  return lceda(exe, args, { timeout: 30_000 });
}
/** `doc format` wrapper. */
export function docFormat(exe, { className, search }) {
  const args = ['doc', 'format'];
  if (search) args.push('--search', search);
  if (className) args.push('--class-name', className);
  return lceda(exe, args, { timeout: 30_000 });
}

/** Invoke a JS function body in a session. `code` is sent over stdin (`--code-file -`). */
export function invoke(exe, sessionId, code, { args, timeout = 60_000 } = {}) {
  const cliArgs = ['invoke', '--session', sessionId, '--code-file', '-', '--timeout', String(timeout)];
  if (args !== undefined) cliArgs.push('--args', JSON.stringify(args ?? {}));
  return lceda(exe, cliArgs, { input: code, timeout: timeout + 15_000 });
}

/** Default projects directory when the client is in half-offline/offline mode (best effort). */
export function defaultProjectsDir() {
  const candidates = [
    process.env.LCEDA_PROJECTS_DIR,
    path.join(os.homedir(), 'Documents', 'LCEDA-Pro', 'projects'),
    path.join(os.homedir(), 'Documents', 'EasyEDA-Pro', 'projects'),
  ].filter(Boolean);
  for (const c of candidates) if (fs.existsSync(c)) return c;
  return null;
}

/** Read the client config.json to find APP_PROJECT_DIR (first entry). */
export function clientProjectDir() {
  for (const cfg of [
    path.join(os.homedir(), 'Documents', 'LCEDA-Pro', 'config.json'),
    path.join(os.homedir(), 'Documents', 'EasyEDA-Pro', 'config.json'),
  ]) {
    try {
      const j = JSON.parse(fs.readFileSync(cfg, 'utf8'));
      if (Array.isArray(j.APP_PROJECT_DIR) && j.APP_PROJECT_DIR.length) return j.APP_PROJECT_DIR[0];
    } catch {
      /* ignore */
    }
  }
  return defaultProjectsDir();
}

export { trySpawn };
