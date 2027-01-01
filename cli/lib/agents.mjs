// Per-agent adapter table + MCP config renderers/mergers used by `pcb3d init`.
// The human-readable mirror of this table lives in adapters/agents.yaml — keep the two
// in sync (cli/test/adapters.test.mjs asserts they agree).
//
// MCP shapes (verified against local references, see docs and adapters/agents.yaml notes):
//   mcpServers : {"mcpServers": {"lceda-pro": {...}}}              — Claude Code .mcp.json,
//                 Cursor .cursor/mcp.json, Antigravity .agents/mcp_config.json,
//                 Gemini CLI .gemini/settings.json (hyper3d-rodin plugin .mcp.json precedent)
//   zcode      : {"mcp": {"servers": {"lceda-pro": {type:"stdio",...}}}}
//                 — <repo>/.zcode/config.json (zcode-guide configuration guide + diagnosing-mcp
//                 skill: strict schema, stdio = {type:"stdio", command:str, args:[str]})
//   codex-toml : [mcp_servers.lceda-pro] TOML snippet appended to .codex/config.toml
//   vscode     : {"servers": {"lceda-pro": {...}}}                 — .vscode/mcp.json (VS Code format)
//   opencode   : {"mcp": {"lceda-pro": {type:"local", command:[exe,...]}}} — opencode.json
//
// Zero dependencies. Node >= 20.

import fs from 'node:fs';
import path from 'node:path';
import { CliError } from './args.mjs';

export const AGENT_IDS = Object.freeze([
  'claude-code',
  'codex',
  'antigravity',
  'zcode',
  'cursor',
  'gemini-cli',
  'copilot',
  'opencode',
]);

export const MCP_SERVER_NAME = 'lceda-pro';

/** Expand `--agents` spec: null/''/'all' → every agent; comma list validated against AGENT_IDS. */
export function resolveAgents(spec) {
  const raw = spec === null || spec === undefined ? 'all' : String(spec).trim();
  if (raw === '' || raw.toLowerCase() === 'all') return [...AGENT_IDS];
  const out = [];
  for (const part of raw.split(',')) {
    const id = part.trim();
    if (!id) continue;
    if (id.toLowerCase() === 'all') {
      for (const a of AGENT_IDS) if (!out.includes(a)) out.push(a);
      continue;
    }
    if (!AGENT_IDS.includes(id)) {
      throw new CliError('UNKNOWN_AGENT', `unknown agent id "${id}"`, `valid ids: ${AGENT_IDS.join(', ')}, all`);
    }
    if (!out.includes(id)) out.push(id);
  }
  if (out.length === 0) {
    throw new CliError('NO_AGENTS', 'empty --agents list', `valid ids: ${AGENT_IDS.join(', ')}, all`);
  }
  return out;
}

/**
 * The adapter for one agent.
 * skillsDirs   — where skill folders are installed (skills themselves are always copied
 *                to BOTH .agents/skills and .claude/skills per CONTRACTS §2)
 * commandsDir  — where adapters/commands/*.md are copied for this agent
 * mcp          — {path, format, template}; template is a kit-root-relative adapter file
 *                containing a literal `<exe>` placeholder (null → generated in code)
 */
export function agentAdapter(id) {
  switch (id) {
    case 'claude-code':
      return {
        id,
        label: 'Claude Code',
        skillsDirs: ['.claude/skills'],
        commandsDir: '.claude/commands',
        mcp: { path: '.mcp.json', format: 'mcpServers', template: 'adapters/mcp/mcp.json' },
        rulesDir: null,
        notes: 'Reads AGENTS.md via the CLAUDE.md @import; project MCP at .mcp.json.',
      };
    case 'codex':
      return {
        id,
        label: 'Codex CLI',
        skillsDirs: ['.agents/skills'],
        commandsDir: '.agents/commands',
        mcp: { path: '.codex/config.toml', format: 'codex-toml', template: 'adapters/codex/config.toml' },
        rulesDir: null,
        notes: 'MCP via a [mcp_servers.lceda-pro] TOML table appended to .codex/config.toml (idempotent).',
      };
    case 'antigravity':
      return {
        id,
        label: 'Antigravity',
        skillsDirs: ['.agents/skills'],
        commandsDir: '.agents/commands',
        mcp: { path: '.agents/mcp_config.json', format: 'mcpServers', template: 'adapters/antigravity/mcp_config.json' },
        rulesDir: '.agents/rules',
        rulesSource: 'adapters/antigravity/rules',
        notes: 'Rules with trigger: always_on / model_decision frontmatter under .agents/rules.',
      };
    case 'zcode':
      return {
        id,
        label: 'ZCode',
        skillsDirs: ['.agents/skills'],
        commandsDir: '.agents/commands',
        mcp: { path: '.zcode/config.json', format: 'zcode', template: 'adapters/zcode/config.json' },
        rulesDir: null,
        notes: 'Workspace config .zcode/config.json uses nested mcp.servers with type:"stdio" (strict schema); .agents/skills and .agents/commands are workspace-scoped fallbacks.',
      };
    case 'cursor':
      return {
        id,
        label: 'Cursor',
        skillsDirs: ['.agents/skills'],
        commandsDir: '.agents/commands',
        mcp: { path: '.cursor/mcp.json', format: 'mcpServers', template: 'adapters/mcp/mcp.json' },
        rulesDir: null,
        notes: 'Same {"mcpServers": …} shape as Claude Code.',
      };
    case 'gemini-cli':
      return {
        id,
        label: 'Gemini CLI',
        skillsDirs: ['.agents/skills'],
        commandsDir: '.agents/commands',
        mcp: { path: '.gemini/settings.json', format: 'mcpServers', template: 'adapters/gemini/settings.json' },
        rulesDir: null,
        notes: 'MCP merged into .gemini/settings.json mcpServers (existing settings preserved).',
      };
    case 'copilot':
      return {
        id,
        label: 'GitHub Copilot',
        skillsDirs: ['.agents/skills'],
        commandsDir: '.agents/commands',
        mcp: { path: '.vscode/mcp.json', format: 'vscode', template: 'adapters/mcp/mcp.json' },
        rulesDir: null,
        notes: 'VS Code format {"servers": {…}} in .vscode/mcp.json (assumption: interactive VS Code Copilot; the Copilot coding agent uses .github/mcp.json with mcpServers — adjust if that is your workflow).',
      };
    case 'opencode':
      return {
        id,
        label: 'OpenCode',
        skillsDirs: ['.agents/skills'],
        commandsDir: '.agents/commands',
        mcp: { path: 'opencode.json', format: 'opencode', template: null },
        rulesDir: null,
        notes: 'opencode.json with {"mcp": {"lceda-pro": {"type": "local", "command": [exe, "--mcp", "stdio"], "enabled": true}}} (OpenCode uses a command array).',
      };
    default:
      throw new CliError('UNKNOWN_AGENT', `no adapter for agent "${id}"`, `valid ids: ${AGENT_IDS.join(', ')}`);
  }
}

/** The stdio MCP entry every agent config ends up pointing at. */
export function stdioEntry(exe) {
  return { command: exe, args: ['--mcp', 'stdio'] };
}

/** Render the MCP config object for a JSON-based format with the detected executable. */
export function renderMcpObject(format, exe) {
  const entry = stdioEntry(exe);
  switch (format) {
    case 'mcpServers':
      return { mcpServers: { [MCP_SERVER_NAME]: entry } };
    case 'zcode':
      // Exact ZCode workspace shape (strict schema — no extra keys are allowed).
      return { mcp: { servers: { [MCP_SERVER_NAME]: { type: 'stdio', ...entry } } } };
    case 'vscode':
      return { servers: { [MCP_SERVER_NAME]: { type: 'stdio', ...entry } } };
    case 'opencode':
      return {
        $schema: 'https://opencode.ai/config.json',
        mcp: { [MCP_SERVER_NAME]: { type: 'local', command: [exe, '--mcp', 'stdio'], enabled: true } },
      };
    default:
      throw new CliError('UNKNOWN_MCP_FORMAT', `unknown MCP format "${format}"`);
  }
}

/** Fallback Codex TOML snippet when adapters/codex/config.toml is missing. */
export function renderCodexToml(exe) {
  return [
    '',
    '# Added by `pcb3d init` — LCEDA Pro MCP bridge (stdio)',
    `[mcp_servers.${MCP_SERVER_NAME}]`,
    `command = ${JSON.stringify(exe)}`,
    'args = ["--mcp", "stdio"]',
    '',
  ].join('\n');
}

// --- template helpers ---------------------------------------------------------------

/** Read a kit-root-relative template file; null when missing. */
export function readKitTemplate(kitRoot, relPath) {
  const p = path.join(kitRoot, ...String(relPath).split('/'));
  if (!fs.existsSync(p)) return null;
  return fs.readFileSync(p, 'utf8');
}

/** Replace {{name}} / {{kit_version}} / {{date}} style placeholders; unknown placeholders are left intact. */
export function renderTemplate(text, vars) {
  return String(text).replace(/\{\{\s*([a-zA-Z_][\w-]*)\s*\}\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
}

// --- config file writers -------------------------------------------------------------

function isPlainObject(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v);
}

export function deepMerge(target, patch) {
  const out = { ...target };
  for (const [k, v] of Object.entries(patch)) {
    if (isPlainObject(v) && isPlainObject(out[k])) out[k] = deepMerge(out[k], v);
    else out[k] = v;
  }
  return out;
}

/**
 * Merge `patch` into the JSON file at absPath (creating it if needed), preserving all
 * existing keys. Throws a typed error instead of clobbering unparseable JSON.
 */
export function writeJsonConfig(absPath, patch) {
  let existing = {};
  let merged = false;
  if (fs.existsSync(absPath)) {
    try {
      const raw = JSON.parse(fs.readFileSync(absPath, 'utf8'));
      if (raw !== null && typeof raw === 'object' && !Array.isArray(raw)) {
        existing = raw;
        merged = true;
      }
    } catch (err) {
      throw new CliError(
        'CONFIG_UNPARSEABLE',
        `${absPath} exists but is not valid JSON — pcb3d would not merge its config into it`,
        `fix or remove the file, then re-run; original parse error: ${err.message}`,
      );
    }
  }
  const next = deepMerge(existing, patch);
  fs.mkdirSync(path.dirname(absPath), { recursive: true });
  fs.writeFileSync(absPath, JSON.stringify(next, null, 2) + '\n');
  return { path: absPath, merged };
}

/**
 * Append a TOML snippet to absPath if its table header is not already present
 * (idempotent). Returns {path, skipped}.
 */
export function writeTomlSnippet(absPath, snippet) {
  const marker = /^\s*\[/m.exec(snippet)?.[0]?.trim() ?? '';
  let existing = '';
  if (fs.existsSync(absPath)) existing = fs.readFileSync(absPath, 'utf8');
  if (marker && existing.includes(marker)) {
    return { path: absPath, skipped: true };
  }
  fs.mkdirSync(path.dirname(absPath), { recursive: true });
  const sep = existing === '' || existing.endsWith('\n\n') ? '' : existing.endsWith('\n') ? '\n' : '\n\n';
  fs.writeFileSync(absPath, existing + sep + snippet);
  return { path: absPath, skipped: false };
}
