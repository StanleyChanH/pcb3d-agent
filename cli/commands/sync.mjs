// `pcb3d sync [--kit-root <path>] [--check] [--prune]`
// Re-copies kit/ + skills/ into the project, diffing against .pcb3d/kit-manifest.json:
//   added           — new files in the kit root, not installed yet
//   updated         — kit source content changed since the last install
//   local_changes   — installed file differs from the manifest (edited locally); sync restores it
//   missing_on_disk — listed in the manifest but deleted locally; sync re-copies it
//   removed_from_kit — source file no longer exists in the kit root: listed, NOT deleted
//                      (unless --prune)
// Never touches user files outside the managed destinations. `--check` only reports and
// exits 1 when there is any drift. Zero dependencies. Node >= 20.
import fs from 'node:fs';
import path from 'node:path';
import { CliError, hasFlag, flagVal } from '../lib/args.mjs';
import { kitVersion, resolveKitRoot } from '../lib/kit-root.mjs';
import {
  MANIFEST_SCHEMA,
  portableKitRoot,
  projectJoin,
  readManifest,
  scanKitSources,
  sha256File,
  toPosix,
  writeManifest,
} from '../lib/manifest.mjs';

/** Remove directories that became empty under baseRel (depth-first; never removes the base itself). */
function pruneEmptyDirs(projectRoot, baseRel) {
  const base = projectJoin(projectRoot, baseRel);
  if (!fs.existsSync(base)) return;
  const visit = (dir) => {
    let entries;
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      return false;
    }
    let emptied = true;
    for (const e of entries) {
      if (e.isDirectory()) {
        if (!visit(path.join(dir, e.name))) emptied = false;
      } else {
        emptied = false;
      }
    }
    if (emptied) {
      try {
        fs.rmdirSync(dir);
        return true;
      } catch {
        return false;
      }
    }
    return false;
  };
  visit(base);
}

function updateProjectYamlVersion(projectRoot, version) {
  const p = path.join(projectRoot, '.pcb3d', 'project.yaml');
  if (!fs.existsSync(p)) return;
  const text = fs.readFileSync(p, 'utf8');
  let next;
  if (/^kit_version:.*$/m.test(text)) {
    next = text.replace(/^kit_version:.*$/m, `kit_version: ${version}`);
  } else if (/^schema:.*$/m.test(text)) {
    next = text.replace(/^(schema:.*$)/m, `$1\nkit_version: ${version}`);
  } else {
    next = text + `\nkit_version: ${version}\n`;
  }
  fs.writeFileSync(p, next);
}

export function cmdSync(ctx) {
  const { flags, cwd } = ctx;
  const projectRoot = path.resolve(cwd);
  if (!fs.existsSync(path.join(projectRoot, '.pcb3d', 'project.yaml'))) {
    throw new CliError(
      'NOT_INITIALISED',
      `${toPosix(path.relative(process.cwd(), projectRoot)) || '.'} is not an initialised pcb3d project`,
      'run "pcb3d init --here"',
    );
  }
  const kit = resolveKitRoot({ explicit: flagVal(flags, 'kit-root'), cwd, need: 'source' });
  if (!kit.valid) {
    throw new CliError(
      'KIT_ROOT_NOT_FOUND',
      'no kit root with kit/ or skills/ found',
      `pass --kit-root <path> or set PCB3D_KIT_ROOT; tried: ${(kit.tried ?? [kit.root]).join(', ')}`,
    );
  }

  const current = readManifest(projectRoot) ?? { schema: MANIFEST_SCHEMA, kit_version: null, files: {} };
  const curFiles = current.files ?? {};
  const freshFiles = scanKitSources(kit.root);

  const removedFromKit = [];
  const missingOnDisk = [];
  const localChanges = [];
  for (const [rel, meta] of Object.entries(curFiles)) {
    if (!(rel in freshFiles)) {
      removedFromKit.push(rel);
      continue;
    }
    const abs = projectJoin(projectRoot, rel);
    if (!fs.existsSync(abs)) {
      missingOnDisk.push(rel);
      continue;
    }
    if (sha256File(abs) !== meta.sha256) localChanges.push(rel);
  }
  const added = [];
  const updated = [];
  for (const [rel, meta] of Object.entries(freshFiles)) {
    if (!(rel in curFiles)) added.push(rel);
    else if (curFiles[rel].sha256 !== meta.sha256) updated.push(rel);
  }
  added.sort();
  updated.sort();
  removedFromKit.sort();
  missingOnDisk.sort();
  localChanges.sort();

  const drift =
    added.length > 0 ||
    updated.length > 0 ||
    missingOnDisk.length > 0 ||
    localChanges.length > 0 ||
    removedFromKit.length > 0;

  if (hasFlag(flags, 'check')) {
    return {
      ok: !drift,
      command: 'sync',
      check: true,
      up_to_date: !drift,
      kit_root: kit.root,
      kit_version: kitVersion(),
      added,
      updated,
      missing_on_disk: missingOnDisk,
      local_changes: localChanges,
      removed_from_kit: removedFromKit,
      hint: drift
        ? 'run "pcb3d sync" to apply (--prune also deletes installed files that no longer exist in the kit)'
        : null,
    };
  }

  // Apply: copy every managed file whose installed copy is missing/older/local-modified.
  const copied = [];
  for (const rel of new Set([...added, ...updated, ...missingOnDisk, ...localChanges])) {
    const meta = freshFiles[rel];
    if (!meta) continue; // removed from kit — handled by --prune below
    const src = projectJoin(kit.root, meta.source_path);
    const dest = projectJoin(projectRoot, rel);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.copyFileSync(src, dest);
    copied.push(rel);
  }

  const pruned = [];
  if (hasFlag(flags, 'prune')) {
    for (const rel of removedFromKit) {
      const abs = projectJoin(projectRoot, rel);
      if (fs.existsSync(abs)) {
        fs.rmSync(abs);
        pruned.push(rel);
      }
    }
    pruneEmptyDirs(projectRoot, '.agents/skills');
    pruneEmptyDirs(projectRoot, '.claude/skills');
    pruneEmptyDirs(projectRoot, '.pcb3d/kit');
  }

  // New manifest: fresh scan; keep entries whose source vanished only when not pruning.
  const files = { ...freshFiles };
  if (!hasFlag(flags, 'prune')) {
    for (const rel of removedFromKit) files[rel] = curFiles[rel];
  }
  writeManifest(projectRoot, {
    schema: MANIFEST_SCHEMA,
    kit_version: kitVersion(),
    generated_at: new Date().toISOString(),
    kit_root: portableKitRoot(projectRoot, kit.root),
    files,
  });
  updateProjectYamlVersion(projectRoot, kitVersion());

  return {
    ok: true,
    command: 'sync',
    kit_root: kit.root,
    kit_version: kitVersion(),
    copied: copied.sort(),
    added,
    updated,
    restored: localChanges,
    missing_on_disk: missingOnDisk,
    removed_from_kit: removedFromKit,
    pruned,
    up_to_date: !drift,
  };
}
