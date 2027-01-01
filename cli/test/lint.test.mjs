// lint-skills tests: allowed frontmatter fields, name==dir, description limits, body length.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { test, before, after } from 'node:test';
import { lintSkills, parseFrontmatter } from '../lib/lint-skills.mjs';
import { tmpDir, writeAll } from './helpers.mjs';

let root;

before(() => {
  root = tmpDir('pcb3d-lint-');
});

after(() => {
  fs.rmSync(root, { recursive: true, force: true });
});

const skill = (name, text) => {
  fs.mkdirSync(path.join(root, 'skills', name), { recursive: true });
  fs.writeFileSync(path.join(root, 'skills', name, 'SKILL.md'), text);
};

test('a well-formed skill passes', () => {
  skill('good', `---
name: good
description: A valid test skill with a reasonable description.
license: Apache-2.0
compatibility: Node >= 20
metadata:
  category: test
---

# good

Body.
`);
  const r = lintSkills(root);
  assert.equal(r.ok, true, JSON.stringify(r.violations));
  assert.ok(r.skills.includes('good'));
});

test('missing required fields, unknown fields and name mismatch are reported', () => {
  skill('bad-name', `---
name: wrong
description: x
extra: not-allowed
---

body
`);
  const r = lintSkills(root);
  assert.equal(r.ok, false);
  const rules = r.violations.filter((v) => v.skill === 'bad-name').map((v) => v.rule);
  assert.ok(rules.includes('name-mismatch'), 'name must equal the directory');
  assert.ok(rules.includes('unknown-field'), 'extra field must be rejected');
  for (const missing of ['license', 'compatibility', 'metadata']) {
    assert.ok(rules.includes('missing-field'), `missing ${missing} must be rejected`);
  }
});

test('empty description and >1024 char description are violations', () => {
  skill('bad-desc', `---
name: bad-desc
description: ""
license: Apache-2.0
compatibility: x
metadata: {}
---

body
`);
  skill('long-desc', `---
name: long-desc
description: ${'x'.repeat(1100)}
license: Apache-2.0
compatibility: x
metadata: {}
---

body
`);
  const r = lintSkills(root);
  const rules = r.violations.map((v) => `${v.skill}:${v.rule}`);
  assert.ok(rules.includes('bad-desc:description-empty'));
  assert.ok(rules.includes('long-desc:description-too-long'));
});

test('body longer than 500 lines is a violation; a directory without SKILL.md is one too', () => {
  skill('long-body', `---
name: long-body
description: ok
license: Apache-2.0
compatibility: x
metadata: {}
---

${'line\n'.repeat(510)}
`);
  fs.mkdirSync(path.join(root, 'skills', 'no-skill-md'), { recursive: true });
  const r = lintSkills(root);
  const rules = r.violations.map((v) => `${v.skill}:${v.rule}`);
  assert.ok(rules.includes('long-body:body-too-long'));
  assert.ok(rules.includes('no-skill-md:missing-skill-md'));
});

test('skills dir missing → ok with zero skills', () => {
  const empty = tmpDir('pcb3d-lint-empty-');
  try {
    const r = lintSkills(empty);
    assert.equal(r.ok, true);
    assert.deepEqual(r.skills, []);
    assert.deepEqual(r.violations, []);
  } finally {
    fs.rmSync(empty, { recursive: true, force: true });
  }
});

test('parseFrontmatter splits frontmatter from body and folds nested keys', () => {
  const { frontmatter, body } = parseFrontmatter('---\nname: x\nmetadata:\n  a: 1\n---\n\nBODY');
  assert.equal(frontmatter.name, 'x');
  assert.match(frontmatter.metadata, /a: 1/);
  assert.equal(body, '\nBODY');
});

test('repo-root lint (when skills exist) must pass', { skip: !fs.existsSync(path.join(process.cwd(), 'skills')) }, () => {
  // Conditional smoke test against the real repo — skipped while skills/ is empty.
  const r = lintSkills(process.cwd());
  assert.deepEqual(r.violations.filter((v) => v.rule !== 'missing-skill-md'), []);
});
