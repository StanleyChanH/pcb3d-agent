// Skill linter (npm script `lint:skills`): validates every `skills/*/SKILL.md` against the
// Agent Skills spec frontmatter rules adopted by this repo (docs/CONTRACTS.md §8):
//   - exactly the 6 allowed frontmatter fields: name, description, license, compatibility, metadata
//     (missing or extra fields are violations)
//   - `name` equals the directory name
//   - `description` non-empty and <= 1024 chars
//   - SKILL.md body (after the frontmatter) <= 500 lines
//
// Usage: node cli/lib/lint-skills.mjs [kit-root]
// Prints a JSON report; exit 1 on violations. Zero dependencies. Node >= 20.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const ALLOWED_FRONTMATTER_FIELDS = Object.freeze([
  'name',
  'description',
  'license',
  'compatibility',
  'metadata',
]);

export const MAX_DESCRIPTION_CHARS = 1024;
export const MAX_BODY_LINES = 500;

/**
 * Minimal frontmatter parser: captures top-level `key:` fields of the first
 * `---` block (nested/list lines are folded into the parent field's value).
 */
export function parseFrontmatter(text) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/.exec(text);
  if (!m) return { frontmatter: null, body: text };
  const fields = {};
  let current = null;
  for (const line of m[1].split(/\r?\n/)) {
    if (!line.trim() || /^\s*#/.test(line)) continue;
    const top = /^([A-Za-z][A-Za-z0-9_-]*)\s*:(.*)$/.exec(line);
    if (top) {
      current = top[1];
      let value = top[2].trim();
      // strip simple YAML scalar quotes so `description: ""` reads as empty
      const q = /^"(.*)"$/.exec(value) ?? /^'(.*)'$/.exec(value);
      if (q) value = q[1];
      fields[current] = value;
    } else if (current) {
      fields[current] = `${fields[current]}\n${line.trim()}`.trim();
    }
  }
  return { frontmatter: fields, body: text.slice(m[0].length) };
}

export function lintSkills(root) {
  const violations = [];
  const skills = [];
  const skillsDir = path.join(root, 'skills');
  if (!fs.existsSync(skillsDir)) {
    return { ok: true, root, skills, violations };
  }
  let entries;
  try {
    entries = fs.readdirSync(skillsDir, { withFileTypes: true });
  } catch (err) {
    return { ok: false, root, skills, violations: [{ skill: null, rule: 'unreadable', message: `cannot read ${skillsDir}: ${err.message}` }] };
  }
  for (const entry of entries.sort((a, b) => (a.name < b.name ? -1 : 1))) {
    if (!entry.isDirectory()) continue;
    const name = entry.name;
    const skillMd = path.join(skillsDir, name, 'SKILL.md');
    const v = (rule, message) => violations.push({ skill: name, rule, message });
    if (!fs.existsSync(skillMd)) {
      v('missing-skill-md', `${name}/SKILL.md not found`);
      continue;
    }
    skills.push(name);
    const text = fs.readFileSync(skillMd, 'utf8');
    const { frontmatter, body } = parseFrontmatter(text);
    if (!frontmatter) {
      v('no-frontmatter', 'SKILL.md does not start with a YAML frontmatter block (--- … ---)');
      continue;
    }
    const keys = Object.keys(frontmatter);
    for (const k of keys) {
      if (!ALLOWED_FRONTMATTER_FIELDS.includes(k)) {
        v('unknown-field', `frontmatter field "${k}" is not allowed (allowed: ${ALLOWED_FRONTMATTER_FIELDS.join(', ')})`);
      }
    }
    for (const k of ALLOWED_FRONTMATTER_FIELDS) {
      if (!(k in frontmatter)) v('missing-field', `required frontmatter field "${k}" is missing`);
    }
    if (frontmatter.name !== undefined && frontmatter.name !== name) {
      v('name-mismatch', `frontmatter name "${frontmatter.name}" must equal the directory name "${name}"`);
    }
    const desc = (frontmatter.description ?? '').replace(/\s+/g, ' ').trim();
    if (!desc) {
      v('description-empty', 'description must be non-empty (it is what triggers the skill)');
    } else if (desc.length > MAX_DESCRIPTION_CHARS) {
      v('description-too-long', `description is ${desc.length} chars (max ${MAX_DESCRIPTION_CHARS})`);
    }
    const bodyLines = body.split(/\r?\n/).length;
    if (bodyLines > MAX_BODY_LINES) {
      v('body-too-long', `SKILL.md body is ${bodyLines} lines (max ${MAX_BODY_LINES})`);
    }
  }
  return { ok: violations.length === 0, root, skills, violations };
}

function defaultRoot() {
  // cli/lib/lint-skills.mjs → repo root is two levels up.
  return path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
}

export function main(argv) {
  const root = path.resolve(argv[0] ?? defaultRoot());
  const report = lintSkills(root);
  process.stdout.write(JSON.stringify(report, null, 2) + '\n');
  process.exitCode = report.ok ? 0 : 1;
}

function isMain() {
  try {
    if (!process.argv[1]) return false;
    const self = fileURLToPath(import.meta.url);
    const entry = process.argv[1];
    return path.resolve(self) === path.resolve(entry) ||
      path.resolve(self).toLowerCase() === path.resolve(entry).toLowerCase();
  } catch {
    return false;
  }
}

if (isMain()) main(process.argv.slice(2));
