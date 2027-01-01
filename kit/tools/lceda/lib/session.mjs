// Project-root discovery and EDA session persistence (`.pcb3d/lceda-session.json`).
import fs from 'node:fs';
import path from 'node:path';
import { lceda } from './cli.mjs';

/** Resolve the hardware project root: --project-root flag > PCB3D_PROJECT env > cwd (walks up to find .pcb3d). */
export function projectRoot(explicit) {
  if (explicit) return path.resolve(explicit);
  if (process.env.PCB3D_PROJECT) return path.resolve(process.env.PCB3D_PROJECT);
  let dir = process.cwd();
  for (let i = 0; i < 8; i++) {
    if (fs.existsSync(path.join(dir, '.pcb3d'))) return dir;
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return process.cwd();
}

export const stateDir = (root) => path.join(root, '.pcb3d');
export const evidenceDir = (root) => path.join(root, '.pcb3d', 'evidence');
export const sessionFile = (root) => path.join(root, '.pcb3d', 'lceda-session.json');

export function readSession(root) {
  try {
    return JSON.parse(fs.readFileSync(sessionFile(root), 'utf8'));
  } catch {
    return null;
  }
}

export function writeSession(root, data) {
  fs.mkdirSync(stateDir(root), { recursive: true });
  fs.writeFileSync(sessionFile(root), JSON.stringify(data, null, 2) + '\n');
}

export function clearSession(root) {
  try {
    fs.unlinkSync(sessionFile(root));
  } catch {
    /* ignore */
  }
}

/** Normalise a path for the CLI: forward slashes, no trailing separator. */
export const cliPath = (p) => path.resolve(p).replace(/\\/g, '/');

/** `session list` → array of live sessions (or [] on failure). */
export function listSessions(exe) {
  const r = lceda(exe, ['session', 'list'], { timeout: 30_000 });
  return r.ok && Array.isArray(r.value) ? r.value : [];
}

/** Find a live session for a given project path (returns the session object or null). */
export function findLiveSession(exe, projectPath) {
  const want = cliPath(projectPath).toLowerCase();
  return listSessions(exe).find((s) => s.status === 'alive' && typeof s.path === 'string' && s.path.toLowerCase() === want) || null;
}

/**
 * Open a project (or a bare editor when no path is given) and persist the session.
 * Returns { ok, value:{sessionId,...} }.
 */
export function openProject(exe, root, { projectPath, headless = true, mode } = {}) {
  const args = ['open'];
  if (projectPath) args.push('--path', cliPath(projectPath));
  // Headless is the CLI default; only ask for the visible variant explicitly. Callers must give the
  // workspace a few seconds before project-level calls (see ensureSession / workers).
  if (!headless) args.push('--no-headless');
  if (mode) args.push('--mode', mode);
  const r = lceda(exe, args, { timeout: 180_000 });
  if (!r.ok) return r;
  writeSession(root, {
    sessionId: r.value.sessionId,
    path: r.value.path || null,
    headless: r.value.headless,
    mode: r.value.mode,
    openedAt: new Date().toISOString(),
    exe,
  });
  return r;
}

/** Close the persisted session if any. `destroy` also closes the window. */
export function closeProject(exe, root, { destroy = true } = {}) {
  const s = readSession(root);
  if (!s) return { ok: true, value: { closed: false, reason: 'no persisted session' } };
  const r = lceda(exe, ['session', 'close', '--session', s.sessionId, '--destroy', String(destroy)], { timeout: 60_000 });
  if (r.ok) clearSession(root);
  return r;
}

/**
 * Return a usable session for `root`: reuse the persisted one when it is still alive,
 * otherwise open `projectPath` (resolved from .pcb3d/project.yaml or hardware/eda/*).
 * Returns { sessionId, reused }.
 */
export async function ensureSession(exe, root, { projectPath, headless = true, mode } = {}) {
  const s = readSession(root);
  if (s && s.sessionId) {
    const live = listSessions(exe).find((x) => x.sessionId === s.sessionId && x.status === 'alive');
    if (live) return { ok: true, sessionId: s.sessionId, reused: true, live };
    clearSession(root);
  }
  const target = projectPath || defaultProjectPath(root);
  const r = openProject(exe, root, { projectPath: target, headless, mode });
  if (!r.ok) return r;
  // Validated on 4.1.148: project-level APIs throw misleading errors ("not logged in", no project)
  // during the first seconds after a session opens. Give the workspace time to settle.
  await new Promise((res) => setTimeout(res, 3000));
  return { ok: true, sessionId: r.value.sessionId, reused: false, live: null, settledMs: 3000 };
}

/** Locate the .eprj3 for this project: `.pcb3d/lceda-project.json` (written by `project create`) or scan hardware/eda. */
export function lcedaProjectFile(root) {
  return path.join(root, '.pcb3d', 'lceda-project.json');
}

export function readLcedaProject(root) {
  try {
    return JSON.parse(fs.readFileSync(lcedaProjectFile(root), 'utf8'));
  } catch {
    return null;
  }
}

export function writeLcedaProject(root, data) {
  fs.mkdirSync(stateDir(root), { recursive: true });
  fs.writeFileSync(lcedaProjectFile(root), JSON.stringify(data, null, 2) + '\n');
}

export function defaultProjectPath(root) {
  const meta = readLcedaProject(root);
  if (meta && meta.path) {
    const p = path.resolve(root, meta.path);
    if (fs.existsSync(p)) return p;
  }
  const edaDir = path.join(root, 'hardware', 'eda');
  if (fs.existsSync(edaDir)) {
    const stack = [edaDir];
    while (stack.length) {
      const d = stack.pop();
      for (const e of fs.readdirSync(d, { withFileTypes: true })) {
        const p = path.join(d, e.name);
        if (e.isFile() && /\.eprj3$/i.test(e.name)) return p;
        if (e.isDirectory() && e.name !== 'sch' && e.name !== 'pcb' && e.name !== 'panel') stack.push(p);
      }
    }
  }
  return null;
}

/** Write evidence JSON (pretty) and return the relative path. */
export function writeEvidence(root, relOrAbs, data) {
  const abs = path.isAbsolute(relOrAbs) ? relOrAbs : path.join(root, relOrAbs);
  fs.mkdirSync(path.dirname(abs), { recursive: true });
  // the live session id (`_session`) is machine-local state and never belongs in committed evidence
  const clean = JSON.parse(JSON.stringify(data, (k, v) => (k === '_session' ? undefined : v)));
  fs.writeFileSync(abs, JSON.stringify(clean, null, 2) + '\n');
  return path.relative(root, abs).replace(/\\/g, '/');
}
