// `pcb3d doctor` detection logic.
// IMPORTANT: doctor never spawns the EDA editor executable — it only checks the PATH
// and well-known install directories, so running it can never open a session.
// Zero dependencies. Node >= 20.

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const IS_WIN = process.platform === 'win32';
const IS_MAC = process.platform === 'darwin';

function existsFile(p) {
  try {
    return fs.statSync(p).isFile();
  } catch {
    return false;
  }
}

function existsDir(p) {
  try {
    return fs.statSync(p).isDirectory();
  } catch {
    return false;
  }
}

export function pathDirs() {
  return (process.env.PATH ?? '').split(path.delimiter).filter(Boolean);
}

/** Find the first existing file on PATH matching one of `names` (adds Windows executable extensions). */
export function findOnPath(names) {
  const exts = IS_WIN ? ['', '.exe', '.cmd', '.bat'] : [''];
  for (const dir of pathDirs()) {
    for (const name of names) {
      for (const ext of exts) {
        const p = path.join(dir, name + ext);
        if (existsFile(p)) return p;
      }
    }
  }
  return null;
}

function spawnVersion(exe, args = ['--version'], timeoutMs = 8000) {
  try {
    const r = spawnSync(exe, args, { shell: false, encoding: 'utf8', timeout: timeoutMs });
    const out = `${r.stdout ?? ''}\n${r.stderr ?? ''}`;
    const m = /(\d+)\.(\d+)(?:\.(\d+))?/.exec(out);
    if (!m) return null;
    return { raw: m[0], major: Number(m[1]), minor: Number(m[2]), patch: Number(m[3] ?? 0) };
  } catch {
    return null;
  }
}

// --- EDA (LCEDA Pro / EasyEDA Pro) -------------------------------------------------

export const EDA_EDITIONS = [
  { edition: 'cn', exe: 'lceda-pro', label: 'LCEDA Pro (CN edition)' },
  { edition: 'intl', exe: 'easyeda-pro', label: 'EasyEDA Pro (international edition)' },
];

function edaCandidateDirs(exe) {
  if (IS_WIN) {
    const localAppData = process.env.LOCALAPPDATA ?? '';
    const programFiles = process.env.ProgramFiles ?? 'C:\\Program Files';
    const pfX86 = process.env['ProgramFiles(x86)'];
    return [
      `D:\\ProgramFiles\\${exe}`,
      path.join(programFiles, exe),
      pfX86 ? path.join(pfX86, exe) : null,
      localAppData ? path.join(localAppData, 'Programs', exe) : null,
    ].filter(Boolean);
  }
  if (IS_MAC) {
    return [`/Applications/${exe}.app/Contents/MacOS/${exe}`];
  }
  return [`/usr/bin/${exe}`, `/usr/local/bin/${exe}`, `/opt/${exe}/${exe}`];
}

/**
 * Detect the EDA executable WITHOUT starting it.
 * @returns {{found:boolean, edition:'cn'|'intl'|null, exe:string|null, path:string|null,
 *            label:string|null, via:string|null, tried:string[]}}
 */
export function detectEda() {
  const tried = [];
  for (const { edition, exe, label } of EDA_EDITIONS) {
    const onPath = findOnPath([exe]);
    if (onPath) {
      return { found: true, edition, exe, path: onPath, label, via: 'PATH', tried };
    }
    for (const cand of edaCandidateDirs(exe)) {
      if (IS_WIN) {
        if (existsDir(cand)) {
          for (const rel of [`${exe}.exe`, path.join('bin', `${exe}.exe`)]) {
            const p = path.join(cand, rel);
            if (existsFile(p)) return { found: true, edition, exe, path: p, label, via: 'install-dir', tried };
          }
          tried.push(cand);
        } else {
          tried.push(cand);
        }
      } else if (existsFile(cand)) {
        return { found: true, edition, exe, path: cand, label, via: 'install-dir', tried };
      } else {
        tried.push(cand);
      }
    }
  }
  return { found: false, edition: null, exe: null, path: null, label: null, via: null, tried };
}

// --- python / uv / git / openscad --------------------------------------------------

export function detectPython() {
  const names = IS_WIN ? ['python', 'python3'] : ['python3', 'python'];
  for (const name of names) {
    const exe = findOnPath([name]);
    if (!exe) continue;
    const version = spawnVersion(exe);
    if (version) return { found: true, exe, version };
  }
  return { found: false, exe: null, version: null };
}

export function detectUv() {
  const exe = findOnPath(['uv']);
  if (!exe) return { found: false, exe: null, version: null };
  return { found: true, exe, version: spawnVersion(exe) };
}

export function detectGit() {
  const exe = findOnPath(['git']);
  if (!exe) return { found: false, exe: null, version: null };
  return { found: true, exe, version: spawnVersion(exe) };
}

export function detectOpenscad() {
  const exe = findOnPath(['openscad']);
  if (exe) return { found: true, path: exe };
  const extra = IS_WIN
    ? [
        'D:\\ProgramFiles\\OpenSCAD\\openscad.exe',
        path.join(process.env.ProgramFiles ?? 'C:\\Program Files', 'OpenSCAD', 'openscad.exe'),
        process.env.LOCALAPPDATA ? path.join(process.env.LOCALAPPDATA, 'Programs', 'OpenSCAD', 'openscad.exe') : null,
      ].filter(Boolean)
    : IS_MAC
      ? ['/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD']
      : ['/usr/bin/openscad', '/usr/local/bin/openscad'];
  for (const p of extra) if (existsFile(p)) return { found: true, path: p };
  return { found: false, path: null };
}

// --- agent CLIs / configs ----------------------------------------------------------

/** Detection table for the supported coding agents (CLI binary on PATH or a config dir in $HOME). */
export const AGENT_DETECTION = [
  { id: 'claude', label: 'Claude Code', bins: ['claude'], cfgs: ['.claude'] },
  { id: 'codex', label: 'Codex CLI', bins: ['codex'], cfgs: ['.codex'] },
  { id: 'antigravity', label: 'Antigravity', bins: ['antigravity'], cfgs: ['.antigravity'] },
  { id: 'zcode', label: 'ZCode', bins: ['zcode'], cfgs: ['.zcode'] },
  { id: 'cursor', label: 'Cursor', bins: ['cursor', 'cursor-agent'], cfgs: ['.cursor'] },
  { id: 'gemini', label: 'Gemini CLI', bins: ['gemini'], cfgs: ['.gemini'] },
  { id: 'copilot', label: 'GitHub Copilot', bins: ['copilot'], cfgs: [], vscodeExt: 'github.copilot' },
  { id: 'opencode', label: 'OpenCode', bins: ['opencode'], cfgs: ['.config/opencode', '.opencode'] },
];

export function detectAgents(home = os.homedir()) {
  return AGENT_DETECTION.map((a) => {
    let via = null;
    let config = null;
    const bin = findOnPath(a.bins);
    if (bin) {
      via = 'PATH';
      config = bin;
    }
    for (const c of a.cfgs) {
      const p = path.join(home, ...c.split('/'));
      if (existsDir(p) || existsFile(p)) {
        if (!via) via = 'config';
        config = config ?? p;
        break;
      }
    }
    if (a.vscodeExt) {
      try {
        const extDir = path.join(home, '.vscode', 'extensions');
        const hit = fs.readdirSync(extDir).some((n) => n.toLowerCase().startsWith(a.vscodeExt));
        if (hit) {
          if (!via) via = 'vscode-extension';
          config = config ?? extDir;
        }
      } catch {
        // no extensions dir — ignore
      }
    }
    return { id: a.id, label: a.label, detected: via !== null, via, config };
  });
}

// --- assembled doctor report -------------------------------------------------------

/** Checks whose `missing` status makes the whole report ok:false. */
const CRITICAL_CHECKS = new Set(['node', 'eda', 'uv']);

export function runDoctor({ cwd = process.cwd() } = {}) {
  const checks = [];

  const nodeMajor = Number(process.versions.node.split('.')[0]);
  checks.push({
    name: 'node',
    status: nodeMajor >= 20 ? 'ok' : 'warn',
    detail: `node ${process.versions.node} (${process.platform})`,
    hint: nodeMajor >= 20 ? null : 'pcb3d requires Node >= 20',
  });

  const eda = detectEda();
  checks.push({
    name: 'eda',
    status: eda.found ? 'ok' : 'missing',
    detail: eda.found
      ? `${eda.label} at ${eda.path} (via ${eda.via})`
      : 'lceda-pro (CN) / easyeda-pro (international) not found on PATH or in common install dirs',
    hint: eda.found
      ? null
      : 'install LCEDA Pro or EasyEDA Pro, or point the LCEDA_EXE environment variable at the executable; the kit tool (tools/lceda) can report the exact version',
  });

  const uv = detectUv();
  checks.push({
    name: 'uv',
    status: uv.found ? 'ok' : 'missing',
    detail: uv.found ? `uv ${uv.version?.raw ?? ''} at ${uv.exe}`.trim() : 'uv not found on PATH',
    hint: uv.found ? null : 'install uv (https://docs.astral.sh/uv/) — required by pcb3d verify and the Python tools',
  });

  const py = detectPython();
  const pyTooOld = py.found && (py.version.major < 3 || (py.version.major === 3 && py.version.minor < 10));
  checks.push({
    name: 'python',
    status: py.found ? (pyTooOld ? 'warn' : 'ok') : 'missing',
    detail: py.found ? `python ${py.version.raw} at ${py.exe}` : 'python not found on PATH',
    hint: py.found
      ? pyTooOld
        ? 'the kit targets Python 3.12; uv can provision it automatically'
        : null
      : 'uv can provision Python 3.12 automatically; or install Python 3.10+',
  });

  const openscad = detectOpenscad();
  checks.push({
    name: 'openscad',
    status: openscad.found ? 'ok' : 'missing',
    detail: openscad.found ? `openscad at ${openscad.path}` : 'openscad not found',
    hint: openscad.found ? null : 'optional: used for enclosure renders (falls back to trimesh + matplotlib)',
  });

  const git = detectGit();
  checks.push({
    name: 'git',
    status: git.found ? 'ok' : 'warn',
    detail: git.found ? `git ${git.version?.raw ?? ''} at ${git.exe}`.trim() : 'git not found on PATH',
    hint: git.found ? null : 'pcb3d init skips `git init` when git is missing',
  });

  for (const a of detectAgents()) {
    checks.push({
      name: `agent:${a.id}`,
      status: a.detected ? 'ok' : 'missing',
      detail: a.detected ? `${a.label} detected via ${a.via} (${a.config})` : `${a.label} not detected`,
      hint: a.detected
        ? null
        : `${a.label} not installed — pcb3d init still writes its config files if you select it`,
    });
  }

  const projectFile = path.join(cwd, '.pcb3d', 'project.yaml');
  const isProject = fs.existsSync(projectFile);
  checks.push({
    name: 'project',
    status: isProject ? 'ok' : 'missing',
    detail: isProject ? `initialised pcb3d project (${projectFile})` : `${cwd} is not an initialised pcb3d project`,
    hint: isProject ? null : 'run "pcb3d init --here" to scaffold this folder',
  });

  const ok = checks.every((c) => !(CRITICAL_CHECKS.has(c.name) && c.status === 'missing'));
  return { ok, checks, command: 'doctor' };
}
