// Content manifest for the installed kit: SHA-256 hashes of every file the CLI
// copies into a project, stored at `.pcb3d/kit-manifest.json` (schema pcb3d/kit-manifest.v1).
//
// Tracked destinations:
//   .pcb3d/kit/**            <- <kit-root>/kit/**
//   .agents/skills/<n>/**    <- <kit-root>/skills/<n>/**
//   .claude/skills/<n>/**    <- <kit-root>/skills/<n>/**   (same sources, two copies)
//
// Manifest keys are POSIX-style paths relative to the project root, so manifests are
// portable across Windows/macOS/Linux. Excluded from kit copies: `.venv/`, `__pycache__/`,
// `*.pyc`. Zero dependencies. Node >= 20.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

export const MANIFEST_SCHEMA = 'pcb3d/kit-manifest.v1';

export const KIT_EXCLUDE_DIRS = new Set(['.venv', '__pycache__']);
export const KIT_EXCLUDE_FILES = /\.pyc$/;

/** Convert a platform path to a POSIX-style manifest key. */
export function toPosix(p) {
  return String(p).split(path.sep).join('/');
}

/** Join path segments and return a POSIX-style relative path. */
export function relJoin(...parts) {
  return toPosix(path.join(...parts));
}

/** Resolve a manifest key (POSIX relative) to an absolute path under projectRoot. */
export function projectJoin(projectRoot, rel) {
  return path.join(projectRoot, ...String(rel).replace(/\\/g, '/').split('/'));
}

export function sha256File(file) {
  const h = crypto.createHash('sha256');
  h.update(fs.readFileSync(file));
  return h.digest('hex');
}

function defaultShouldKeep(name, isDir) {
  if (isDir && KIT_EXCLUDE_DIRS.has(name)) return false;
  if (!isDir && KIT_EXCLUDE_FILES.test(name)) return false;
  return true;
}

/** Walk a directory; returns sorted absolute file paths (skips excluded dirs/files). */
export function walkFiles(dir, shouldKeep = defaultShouldKeep) {
  const out = [];
  if (!fs.existsSync(dir)) return out;
  const visit = (d) => {
    let entries;
    try {
      entries = fs.readdirSync(d, { withFileTypes: true });
    } catch {
      return;
    }
    for (const e of entries) {
      const isDir = e.isDirectory();
      if (!shouldKeep(e.name, isDir)) continue;
      const abs = path.join(d, e.name);
      if (isDir) visit(abs);
      else if (e.isFile()) out.push(abs);
    }
  };
  visit(dir);
  return out.sort();
}

/** Recursive copy honoring the kit exclusions. Returns the number of files copied. */
export function copyTree(src, dest, { force = true } = {}) {
  if (!fs.existsSync(src)) return 0;
  let count = 0;
  const visit = (s, d) => {
    for (const e of fs.readdirSync(s, { withFileTypes: true })) {
      const isDir = e.isDirectory();
      if (!defaultShouldKeep(e.name, isDir)) continue;
      const sp = path.join(s, e.name);
      const dp = path.join(d, e.name);
      if (isDir) {
        fs.mkdirSync(dp, { recursive: true });
        visit(sp, dp);
      } else if (e.isFile()) {
        fs.mkdirSync(d, { recursive: true });
        if (!force && fs.existsSync(dp)) continue;
        fs.copyFileSync(sp, dp);
        count++;
      }
    }
  };
  visit(src, dest);
  return count;
}

/** Sorted skill names under <kitRoot>/skills (only directories that contain a SKILL.md). */
export function listKitSkills(kitRoot) {
  const dir = path.join(kitRoot, 'skills');
  let entries;
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return [];
  }
  const names = [];
  for (const e of entries) {
    if (e.isDirectory() && fs.existsSync(path.join(dir, e.name, 'SKILL.md'))) names.push(e.name);
  }
  return names.sort();
}

/**
 * Hash every source file that WOULD be installed, keyed by destination path relative to
 * the project root: { '<dest rel>': { sha256, source: 'kit'|'skills', source_path } }.
 * Used to build a fresh manifest and to diff against the installed one.
 */
export function scanKitSources(kitRoot) {
  const files = {};
  const kitSrc = path.join(kitRoot, 'kit');
  for (const abs of walkFiles(kitSrc)) {
    const rel = path.relative(kitSrc, abs);
    files[relJoin('.pcb3d', 'kit', rel)] = {
      sha256: sha256File(abs),
      source: 'kit',
      source_path: relJoin('kit', rel),
    };
  }
  for (const skill of listKitSkills(kitRoot)) {
    const src = path.join(kitRoot, 'skills', skill);
    for (const abs of walkFiles(src)) {
      const rel = path.relative(src, abs);
      const sp = relJoin('skills', skill, rel);
      for (const base of ['.agents', '.claude']) {
        files[relJoin(base, 'skills', skill, rel)] = {
          sha256: sha256File(abs),
          source: 'skills',
          source_path: sp,
        };
      }
    }
  }
  return files;
}

export function manifestAbsPath(projectRoot) {
  return path.join(projectRoot, '.pcb3d', 'kit-manifest.json');
}

export function readManifest(projectRoot) {
  const p = manifestAbsPath(projectRoot);
  if (!fs.existsSync(p)) return null;
  try {
    return JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch {
    return null;
  }
}

export function writeManifest(projectRoot, manifest) {
  const p = manifestAbsPath(projectRoot);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, JSON.stringify(manifest, null, 2) + '\n');
}

/** Machine-independent form of the kit root for the manifest: relative to the project when possible. */
export function portableKitRoot(projectRoot, kitRoot) {
  const rel = path.relative(projectRoot, kitRoot);
  return path.isAbsolute(rel) ? '<external>' : rel.split(path.sep).join('/');
}

export function buildManifest({ projectRoot, kitRoot, kitVersion }) {
  return {
    schema: MANIFEST_SCHEMA,
    kit_version: kitVersion,
    generated_at: new Date().toISOString(),
    kit_root: portableKitRoot(projectRoot, kitRoot),
    files: scanKitSources(kitRoot),
  };
}

/**
 * Compare installed files against a manifest:
 *   changed — file exists but its hash differs (edited locally or replaced by an older kit)
 *   missing — file listed in the manifest but gone from disk
 *   added   — file on disk under a managed destination but not listed in the manifest
 */
export function diffManifest(projectRoot, manifest) {
  const files = manifest?.files ?? {};
  const changed = [];
  const missing = [];
  for (const [rel, meta] of Object.entries(files)) {
    const abs = projectJoin(projectRoot, rel);
    if (!fs.existsSync(abs)) {
      missing.push(rel);
      continue;
    }
    if (sha256File(abs) !== meta.sha256) changed.push(rel);
  }
  const added = [];
  for (const base of ['.pcb3d/kit', '.agents/skills', '.claude/skills']) {
    const absBase = projectJoin(projectRoot, base);
    for (const abs of walkFiles(absBase)) {
      const rel = relJoin(base, path.relative(absBase, abs));
      if (!(rel in files)) added.push(rel);
    }
  }
  return { changed: changed.sort(), missing: missing.sort(), added: added.sort() };
}
