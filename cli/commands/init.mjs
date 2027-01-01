// `pcb3d init [dir] [--here] [--name N] [--agents …] [--force] [--no-git] [--kit-root <path>]`
// Creates the generated-project layout of docs/CONTRACTS.md §2 in the target directory.
// Never touches user content (hardware/, enclosure/, docs/ — docs/spec.md is written once).
// git init runs via spawnFileSync-equivalent (spawnSync, shell:false) and failures are ignored.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { CliError, hasFlag, flagVal } from '../lib/args.mjs';
import { kitVersion, resolveKitRoot } from '../lib/kit-root.mjs';
import { copyTree, listKitSkills, toPosix, buildManifest, writeManifest } from '../lib/manifest.mjs';
import { newState, readState, writeState } from '../lib/state.mjs';
import {
  agentAdapter,
  readKitTemplate,
  renderCodexToml,
  renderMcpObject,
  renderTemplate,
  resolveAgents,
  stdioEntry,
  writeJsonConfig,
  writeTomlSnippet,
} from '../lib/agents.mjs';
import { detectEda } from '../lib/doctor.mjs';

/** Empty scaffold directories created on every init (with .gitkeep when left empty). */
const GITKEEP_DIRS = [
  'hardware/eda',
  'hardware/exports',
  'hardware/fab',
  'enclosure',
  'docs/review',
  '.pcb3d/evidence',
];

function yamlStr(s) {
  return /^[\w.+-]+$/.test(s) ? s : JSON.stringify(s);
}

function unquote(s) {
  const m = /^"(.*)"$/.exec(s) ?? /^'(.*)'$/.exec(s);
  return m ? m[1] : s;
}

/** Minimal flat top-level YAML field reader (enough to preserve name/created_at). */
function parseFlatYaml(text) {
  const out = {};
  for (const line of String(text).split(/\r?\n/)) {
    const m = /^([A-Za-z_][\w-]*):\s*(.*)$/.exec(line);
    if (m) out[m[1]] = m[2].trim();
  }
  return out;
}

function writeProjectYaml(abs, { name, kitVersion: kv, createdAt, agents }) {
  const lines = [
    'schema: pcb3d/project.v1',
    `name: ${yamlStr(name)}`,
    `kit_version: ${kv}`,
    `created_at: ${createdAt}`,
    'agents:',
    ...agents.map((a) => `  - ${a}`),
    'eda:',
    '  edition: auto',
    '  exe: null',
    '',
  ];
  fs.mkdirSync(path.dirname(abs), { recursive: true });
  fs.writeFileSync(abs, lines.join('\n'));
}

export function cmdInit(ctx) {
  const { flags, positionals, cwd } = ctx;
  const force = hasFlag(flags, 'force');
  const dirArg = hasFlag(flags, 'here') ? '.' : (positionals[0] ?? '.');
  const target = path.resolve(cwd, dirArg);
  fs.mkdirSync(target, { recursive: true });

  const projectYamlAbs = path.join(target, '.pcb3d', 'project.yaml');
  const already = fs.existsSync(projectYamlAbs);
  if (already && !force) {
    throw new CliError(
      'ALREADY_INITIALISED',
      `${toPosix(path.relative(cwd, target)) || '.'} already contains .pcb3d/project.yaml`,
      're-run with --force to refresh kit-managed files (user content under hardware/, enclosure/ and docs/ is preserved)',
    );
  }

  const kit = resolveKitRoot({ explicit: flagVal(flags, 'kit-root'), cwd, need: 'full' });
  if (!kit.valid) {
    throw new CliError(
      'KIT_ROOT_NOT_FOUND',
      'no pcb3d kit root found (a kit root has adapters/ + templates/, plus skills/ and/or kit/)',
      `pass --kit-root <path> or set PCB3D_KIT_ROOT; tried: ${(kit.tried ?? [kit.root]).join(', ')}`,
    );
  }

  const warnings = [];
  const kv = kitVersion();

  // project name + creation date (preserved on --force re-init)
  let name = flagVal(flags, 'name');
  let createdAt = new Date().toISOString();
  if (already) {
    const prev = parseFlatYaml(fs.readFileSync(projectYamlAbs, 'utf8'));
    if (!name && prev.name) name = unquote(prev.name);
    if (prev.created_at) createdAt = unquote(prev.created_at);
  }
  if (!name) name = path.basename(target) || 'hardware-project';

  const agents = resolveAgents(flagVal(flags, 'agents', 'all'));

  // 1) skills/* → .agents/skills/<name> AND .claude/skills/<name>
  const skillsInstalled = [];
  for (const skill of listKitSkills(kit.root)) {
    const src = path.join(kit.root, 'skills', skill);
    copyTree(src, path.join(target, '.agents', 'skills', skill));
    copyTree(src, path.join(target, '.claude', 'skills', skill));
    skillsInstalled.push(skill);
  }
  if (skillsInstalled.length === 0) warnings.push('kit root has no skills/ — no skills were copied');

  // 2) kit/ → .pcb3d/kit (excludes .venv, __pycache__, *.pyc)
  const kitFiles = copyTree(path.join(kit.root, 'kit'), path.join(target, '.pcb3d', 'kit'));
  if (kitFiles === 0) warnings.push('kit root has no kit/ directory — .pcb3d/kit is empty');

  // 3) templates — docs/spec.md is user content and is never overwritten
  const vars = { name, kit_version: kv, date: createdAt.slice(0, 10) };
  const written = [];
  const writeTemplate = (tplRel, destRel, { overwrite }) => {
    const tpl = readKitTemplate(kit.root, `templates/${tplRel}`);
    if (tpl === null) {
      warnings.push(`missing template templates/${tplRel}`);
      return;
    }
    const dest = path.join(target, ...destRel.split('/'));
    if (!overwrite && fs.existsSync(dest)) return;
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.writeFileSync(dest, renderTemplate(tpl, vars));
    written.push(destRel);
  };
  writeTemplate('AGENTS.md.tpl', 'AGENTS.md', { overwrite: force });
  writeTemplate('CLAUDE.md.tpl', 'CLAUDE.md', { overwrite: force });
  writeTemplate('README.md.tpl', 'README.md', { overwrite: force });
  writeTemplate('gitignore.tpl', '.gitignore', { overwrite: force });
  writeTemplate('docs/spec.md.tpl', 'docs/spec.md', { overwrite: false });
  writeTemplate('firmware/README.md', 'firmware/README.md', { overwrite: force });

  // 4) always-present scaffold dirs (+ .gitkeep when empty)
  const dirs = [];
  for (const d of GITKEEP_DIRS) {
    const abs = path.join(target, ...d.split('/'));
    fs.mkdirSync(abs, { recursive: true });
    if (fs.readdirSync(abs).length === 0) fs.writeFileSync(path.join(abs, '.gitkeep'), '');
    dirs.push(d);
  }

  // 5) agent adapter configs (MCP for each selected agent; antigravity rules)
  const eda = detectEda();
  const exe = eda.found ? eda.path : 'lceda-pro';
  if (!eda.found) {
    warnings.push(
      'lceda-pro / easyeda-pro not detected — MCP configs fall back to the bare command "lceda-pro" ' +
        '(override with the LCEDA_EXE environment variable or re-run "pcb3d init --force" after installing)',
    );
  }
  const configs = [];
  for (const id of agents) {
    const a = agentAdapter(id);
    if (a.mcp) {
      const destAbs = path.join(target, ...a.mcp.path.split('/'));
      if (a.mcp.format === 'codex-toml') {
        const tpl = readKitTemplate(kit.root, a.mcp.template);
        const snippet = tpl !== null ? tpl.replaceAll('<exe>', exe) : renderCodexToml(exe);
        writeTomlSnippet(destAbs, snippet);
      } else {
        writeJsonConfig(destAbs, renderMcpObject(a.mcp.format, exe));
      }
      configs.push(a.mcp.path);
    }
    if (a.rulesDir && a.rulesSource) {
      const n = copyTree(path.join(kit.root, ...a.rulesSource.split('/')), path.join(target, ...a.rulesDir.split('/')));
      if (n === 0) warnings.push(`no rule files found under ${a.rulesSource} for agent ${id}`);
    }
  }
  // generic MCP fallback (CONTRACTS §2: .agents/mcp.json) — always written
  writeJsonConfig(path.join(target, '.agents', 'mcp.json'), { mcpServers: { 'lceda-pro': stdioEntry(exe) } });
  configs.push('.agents/mcp.json');
  // slash commands → .claude/commands and .agents/commands (both, per CONTRACTS §2)
  for (const dest of ['.claude/commands', '.agents/commands']) {
    const n = copyTree(path.join(kit.root, 'adapters', 'commands'), path.join(target, ...dest.split('/')));
    if (n === 0) warnings.push(`no slash commands found under adapters/commands (${dest} left empty)`);
  }

  // 6) .pcb3d metadata: project.yaml, state.json (progress preserved on --force), kit-manifest.json
  writeProjectYaml(projectYamlAbs, { name, kitVersion: kv, createdAt, agents });

  let state = null;
  try {
    state = readState(target);
  } catch {
    warnings.push('.pcb3d/state.json was unreadable — reset to a fresh state');
  }
  if (!state) state = newState(name);
  state.project = name;
  writeState(target, state);

  const manifest = buildManifest({ projectRoot: target, kitRoot: kit.root, kitVersion: kv });
  writeManifest(target, manifest);

  // 7) best-effort `git init` (never through a shell, failures ignored)
  let gitInitialised = false;
  if (!hasFlag(flags, 'no-git') && !fs.existsSync(path.join(target, '.git'))) {
    try {
      const r = spawnSync('git', ['init'], { cwd: target, shell: false, stdio: 'ignore' });
      gitInitialised = !r.error;
    } catch {
      gitInitialised = false;
    }
  }

  return {
    ok: true,
    command: 'init',
    project: name,
    path: toPosix(path.relative(cwd, target)) || '.',
    kit_root: kit.root,
    kit_version: kv,
    agents,
    eda: { detected: eda.found, edition: eda.edition, exe },
    created: {
      skills: skillsInstalled,
      kit_files: kitFiles,
      templates: written,
      dirs,
      configs,
      manifest_entries: Object.keys(manifest.files).length,
    },
    git_initialised: gitInitialised,
    warnings,
    next_steps: [
      'run: pcb3d status  (see the stage table)',
      'start the spec stage: /hw-spec or the hw-workflow skill — fill docs/spec.md',
      'close the stage: pcb3d gate spec --passed --evidence docs/spec.md',
    ],
  };
}
