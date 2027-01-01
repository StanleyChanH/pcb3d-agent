// Locate the pcb3d kit root (the repo that holds skills/, kit/, adapters/, templates/).
//
// Resolution order (first candidate that passes the requested check wins):
//   1. explicit --kit-root option
//   2. PCB3D_KIT_ROOT environment variable
//   3. parent of the cli/ directory — correct both when running from the repo
//      (kit root = repo root) and when running from an installed copy at
//      <project>/.pcb3d/kit/cli/ (kit root = .pcb3d/kit) or from a plugin install
//      (${CLAUDE_PLUGIN_ROOT}/cli) where the plugin root IS the kit repo.
//   4. <cwd>/.pcb3d/kit (the project's own installed copy)
//
// Zero dependencies. Node >= 20.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

/** Absolute path of the cli/ directory this module is part of. */
export function cliDir() {
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
}

/** Default kit root: parent of cli/. */
export function defaultKitRoot() {
  return path.resolve(cliDir(), '..');
}

/** CLI/kit version, read from cli/package.json (always shipped with the CLI). */
export function kitVersion() {
  try {
    const pkg = JSON.parse(fs.readFileSync(path.join(cliDir(), 'package.json'), 'utf8'));
    return typeof pkg.version === 'string' ? pkg.version : '0.0.0';
  } catch {
    return '0.0.0';
  }
}

/** A "source" kit root can install kit/ + skills/ (used by sync, and init's copy steps). */
export function hasKitSources(root) {
  return fs.existsSync(path.join(root, 'kit')) || fs.existsSync(path.join(root, 'skills'));
}

/** A "full" kit root can also scaffold a project: adapters/ + templates/ (used by init). */
export function isFullKitRoot(root) {
  return fs.existsSync(path.join(root, 'adapters')) && fs.existsSync(path.join(root, 'templates'));
}

/**
 * @param {object} opts
 * @param {string|null} opts.explicit  --kit-root value (highest priority; if given but
 *                                     invalid, the result is invalid — no silent fallback)
 * @param {string} opts.cwd            current working directory
 * @param {'source'|'full'} opts.need  which capability the kit root must have
 * @returns {{root:string, source:string, valid:boolean, tried?:string[]}}
 */
export function resolveKitRoot({ explicit = null, cwd = process.cwd(), need = 'source' } = {}) {
  const check = need === 'full' ? isFullKitRoot : hasKitSources;
  const candidates = [];
  if (explicit) candidates.push({ root: path.resolve(explicit), source: '--kit-root' });
  if (process.env.PCB3D_KIT_ROOT) {
    candidates.push({ root: path.resolve(process.env.PCB3D_KIT_ROOT), source: 'PCB3D_KIT_ROOT' });
  }
  candidates.push({ root: defaultKitRoot(), source: 'cli-parent' });
  candidates.push({ root: path.resolve(cwd, '.pcb3d', 'kit'), source: 'project-kit' });

  for (const c of candidates) {
    if (check(c.root)) return { ...c, valid: true };
  }
  const fallback = candidates[0] ?? { root: defaultKitRoot(), source: 'default' };
  return { ...fallback, valid: false, tried: candidates.map((c) => c.root) };
}
