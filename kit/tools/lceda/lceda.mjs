#!/usr/bin/env node
// pcb3d-agent · tools/lceda — typed command line over the official lceda-pro / easyeda-pro CLI.
// See docs/CONTRACTS.md §3. Output: one JSON object, exit 0 on ok, 1 on failure.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  detectExe, lceda, invoke, help, versionOk, parseVersion, docApi, docFormat, clientProjectDir, EDITIONS,
} from './lib/cli.mjs';
import {
  projectRoot, evidenceDir, readSession, writeSession, clearSession, listSessions, ensureSession,
  openProject, closeProject, writeEvidence, defaultProjectPath, readLcedaProject, writeLcedaProject, cliPath,
} from './lib/session.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const WORKERS = path.join(HERE, 'workers');
const MM = 1 / 0.0254; // mm → mil

// ---------- argument parsing ----------
function parseArgs(argv) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const key = a.slice(2);
      const next = argv[i + 1];
      if (next === undefined || next.startsWith('--')) out[key] = true;
      else { out[key] = next; i++; }
    } else out._.push(a);
  }
  return out;
}
const num = (v) => (v === undefined || v === true ? NaN : Number(v));
const listOf = (v) => (v === undefined || v === true ? [] : String(v).split(',').map((s) => s.trim()).filter(Boolean));
const nums = (v) => (Array.isArray(v) ? v : listOf(v)).map(Number);
const fail = (code, message, hint) => ({ ok: false, error: { code, message, ...(hint ? { hint } : {}) } });
const okr = (value) => ({ ok: true, value });
const emit = (obj, pretty) => {
  console.log(JSON.stringify(obj, null, pretty ? 2 : 0));
};

// ---------- error normalisation ----------
function mapInvoke(r) {
  if (r.ok) return r;
  const err = r.error || {};
  const m = String(err.message || '').match(/PCB3D:([A-Z_]+):\s*([\s\S]*)/);
  if (m) return fail(m[1], m[2].replace(/^PCB3D:[A-Z_]+:\s*/, '').slice(0, 1200));
  if (err.code === 'EXECUTION_ERROR') return fail('EDA_ERROR', err.message.slice(0, 1200));
  if (err.code === 'REQUEST_TIMEOUT') return fail('TIMEOUT', err.message, 'The code keeps running inside the editor. Increase --timeout or split the work.');
  if (err.code === 'SESSION_NOT_FOUND' || /session/i.test(err.message || '')) return fail('SESSION_LOST', err.message, 'Run `open` again (the persisted session was cleared).');
  return fail(err.code || 'CLI_ERROR', err.message || 'CLI failure');
}

// ---------- worker execution ----------
function workerCode(name) {
  const bare = fs.readFileSync(path.join(WORKERS, '_bare.js'), 'utf8');
  const ctx = fs.readFileSync(path.join(WORKERS, '_context.js'), 'utf8');
  const body = fs.readFileSync(path.join(WORKERS, `${name}.js`), 'utf8');
  return `${bare}\n${ctx}\n// ---- worker: ${name} ----\n${body}`;
}
function bareWorkerCode(name) {
  const bare = fs.readFileSync(path.join(WORKERS, '_bare.js'), 'utf8');
  const body = fs.readFileSync(path.join(WORKERS, `${name}.js`), 'utf8');
  return `${bare}\n// ---- worker: ${name} ----\n${body}`;
}
async function withSession(root, exe, a, { headless = true } = {}) {
  const projectPath = a.project ? path.resolve(a.project) : defaultProjectPath(root);
  if (!projectPath && !readSession(root)) return fail('NO_PROJECT_PATH', 'No .eprj3 found. Run `project create` first or pass --project <path.eprj3>.');
  const s = ensureSession(exe, root, { projectPath, headless, mode: a.mode });
  if (s.ok === false) {
    if (/ENOENT|CLI_UNAVAILABLE/.test(s.error?.message || '')) return fail('CLI_UNAVAILABLE', s.error.message, 'Install the LCEDA/EasyEDA Pro desktop client (≥ 4.1.70) or set LCEDA_EXE.');
    return s;
  }
  return s;
}
async function runWorker(root, exe, name, args, { timeout = 90_000, headless = true, projectOverride } = {}) {
  const s = await withSession(root, exe, projectOverride ? { project: projectOverride } : {}, { headless });
  if (s.ok === false) return s;
  let mapped = mapInvoke(invoke(exe, s.sessionId, workerCode(name), { args, timeout }));
  // Freshly opened sessions can report NO_PROJECT/NO_BOARD for the first seconds while the project
  // tree loads (validated on 4.1.148). Retry a few times before giving up.
  const transient = new Set(['NO_PROJECT', 'NO_BOARD', 'NO_PAGE', 'BOARD_NOT_FOUND']);
  for (let attempt = 0; attempt < 4 && !mapped.ok && transient.has(mapped.error.code); attempt++) {
    await new Promise((res) => setTimeout(res, 2500));
    mapped = mapInvoke(invoke(exe, s.sessionId, workerCode(name), { args, timeout }));
  }
  if (mapped.ok) mapped.value = { ...mapped.value, _session: { id: s.sessionId, reused: s.reused } };
  else if (mapped.error.code === 'SESSION_LOST') clearSession(root);
  return mapped;
}
function writeB64(file, rel) {
  const abs = path.isAbsolute(rel) ? rel : path.resolve(rel);
  fs.mkdirSync(path.dirname(abs), { recursive: true });
  fs.writeFileSync(abs, Buffer.from(file.b64, 'base64'));
  return abs;
}

// ---------- commands ----------
function cmdDoctor(a) {
  const exe = detectExe();
  const checks = [];
  if (!exe) checks.push({ name: 'eda', status: 'missing', detail: 'lceda-pro / easyeda-pro not found', hint: 'Install the LCEDA Pro (or EasyEDA Pro) desktop client ≥ 4.1.70 and make sure its folder is on PATH, or set LCEDA_EXE.' });
  else {
    const h = help(exe.exe);
    const ver = h.version;
    const okV = versionOk(ver);
    checks.push({ name: 'eda', status: okV === false ? 'warn' : 'ok', detail: `${exe.label} ${ver || '(version unknown)'} via ${exe.exe} [${exe.source}]`, hint: okV === false ? `CLI needs ≥ ${MIN}` : undefined });
    const d = lceda(exe.exe, ['doctor'], { timeout: 30_000 });
    const auth = lceda(exe.exe, ['auth', 'status'], { timeout: 30_000 });
    const value = d.ok ? d.value : {};
    checks.push({ name: 'bridge', status: d.ok ? (value.connected ? 'ok' : 'warn') : 'warn', detail: d.ok ? `connected=${value.connected} bridgeVersion=${value.bridgeVersion} mode=${auth.ok ? auth.value.mode : '?'}` : d.error.message, hint: value.connected ? undefined : 'Editor not running. It starts automatically on `open` (half-offline mode needs no sign-in).' });
    if (auth.ok) checks.push({ name: 'auth', status: auth.value.loggedIn ? 'ok' : 'warn', detail: `${auth.value.status} (${auth.value.mode || ''})`, hint: auth.value.loggedIn ? undefined : 'Half-offline works without sign-in for local projects; online projects and some library features need a login.' });
  }
  checks.push({ name: 'node', status: process.versions.node.split('.')[0] >= 20 ? 'ok' : 'warn', detail: `node ${process.versions.node}` });
  const root = projectRoot(a['project-root']);
  checks.push({ name: 'project', status: fs.existsSync(path.join(root, '.pcb3d')) ? 'ok' : 'warn', detail: fs.existsSync(path.join(root, '.pcb3d')) ? `initialised at ${root}` : `${root} is not a pcb3d project (run \`pcb3d init\`)` });
  const meta = readLcedaProject(root);
  const sess = readSession(root);
  if (meta && meta.path) checks.push({ name: 'eda-project', status: fs.existsSync(path.resolve(root, meta.path)) ? 'ok' : 'warn', detail: meta.path });
  if (sess) checks.push({ name: 'session', status: 'ok', detail: `persisted session ${sess.sessionId} (${sess.headless ? 'headless' : 'visible'})` });
  return okr({ exe: exe ? { exe: exe.exe, edition: exe.edition, label: exe.label, version: help(exe.exe).version } : null, checks, minVersion: MIN, root });
}
const MIN = '4.1.70';

function cmdApi(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const cls = a.class ? String(a.class).replace(/^([a-z]+)_/, (_, p) => p.toUpperCase() + '_') : undefined;
  const r = a.search ? docApi(exe.exe, { search: String(a.search) }) : docApi(exe.exe, { className: cls, methodName: a.method ? String(a.method) : undefined });
  if (!r.ok) return fail(r.error.code, r.error.message, 'Class names are PascalCase at runtime (pcb_Drc) and in docs (PCB_Drc); both are accepted here.');
  return r;
}
function cmdApiFormat(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const r = docFormat(exe.exe, { className: a.class, search: a.search });
  return r.ok ? r : fail(r.error.code, r.error.message);
}

async function cmdOpen(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  const projectPath = a.project ? path.resolve(a.project) : defaultProjectPath(root);
  const r = openProject(exe.exe, root, { projectPath, headless: !a['no-headless'], mode: a.mode });
  if (!r.ok) return fail(r.error.code, r.error.message);
  const meta = readLcedaProject(root);
  return okr({ sessionId: r.value.sessionId, path: r.value.path, headless: r.value.headless, mode: r.value.mode, board: meta ? meta.board : null });
}
async function cmdClose(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  return closeProject(exe.exe, root, { destroy: !a['no-destroy'] });
}
function cmdSession() {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot();
  const persisted = readSession(root);
  const live = listSessions(exe.exe);
  return okr({ persisted, live, note: 'Only sessions opened by this tool are closed by `close`; user-opened windows are listed but never touched.' });
}

async function cmdProjectCreate(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  const name = String(a.name || '').trim();
  if (!name) return fail('BAD_NAME', 'Missing --name');
  const dir = path.resolve(root, a.dir || 'hardware/eda');
  const target = path.join(dir, name, `${name}.eprj3`);
  if (fs.existsSync(target) && !a.force) return fail('EXISTS', `${target} already exists (use --force to reuse it)`);
  if (fs.existsSync(target) && a.force) {
    const r = openProject(exe.exe, root, { projectPath: target });
    writeLcedaProject(root, { name, path: path.relative(root, target).replace(/\\/g, '/'), board: 'Board1' });
    return r.ok ? okr({ name, path: target, reused: true, sessionId: r.value.sessionId }) : fail(r.error.code, r.error.message);
  }
  // 1) the target folder must exist BEFORE the session opens (validated: with a missing parent
  //    directory openProject() fails with "not logged in" even in half-offline mode)
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const bare = openProject(exe.exe, root, { projectPath: target });
  if (!bare.ok) return fail(bare.error.code, bare.error.message);
  await new Promise((res) => setTimeout(res, 3000)); // let the workspace initialise (see lib/session.mjs)
  const r = mapInvoke(invoke(exe.exe, bare.value.sessionId, bareWorkerCode('project-create'), { args: { name, description: a.description }, timeout: 120_000 }));
  if (!r.ok) { lceda(exe.exe, ['session', 'close', '--session', bare.value.sessionId, '--destroy', 'true']); clearSession(root); return r; }
  // 2) close the bare session so the folder can move
  lceda(exe.exe, ['session', 'close', '--session', bare.value.sessionId, '--destroy', 'true']);
  clearSession(root);
  // 3) relocate the .eprj3 folder into the project repo
  const candidates = [...(r.value.projectsPaths || []), clientProjectDir()].filter(Boolean);
  let src = null;
  for (const c of candidates) { const p = path.join(c, name); if (fs.existsSync(path.join(p, `${name}.eprj3`))) { src = p; break; } }
  if (!src) return fail('RELOCATE_FAILED', `Created project "${name}" but could not find its folder under`, candidates);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.cpSync(src, path.join(dir, name), { recursive: true });
  if (!fs.existsSync(path.join(dir, name, `${name}.eprj3`))) return fail('RELOCATE_FAILED', `Copy from ${src} did not produce ${target}`);
  try { fs.rmSync(src, { recursive: true, force: true }); } catch { /* leave the original if it cannot be removed */ }
  // 4) reopen from the repo location and persist
  const reopened = openProject(exe.exe, root, { projectPath: target });
  if (!reopened.ok) return fail(reopened.error.code, reopened.error.message, 'The project was created and relocated; run `open --project <path>` manually.');
  writeLcedaProject(root, { name, path: path.relative(root, target).replace(/\\/g, '/'), board: (r.value.boards[0] || {}).name || 'Board1', createdAt: new Date().toISOString() });
  return okr({ name, path: target, boards: r.value.boards, sessionId: reopened.value.sessionId, relocatedFrom: src });
}

async function cmdExport(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  const what = listOf(a.what);
  if (!what.length) return fail('BAD_WHAT', 'Pass --what gerber,bom,cpl,step,pdf');
  const meta = readLcedaProject(root);
  const name = String(a.name || (meta ? meta.name : 'board')).replace(/[^\w-]/g, '_');
  const fabDir = path.resolve(root, a.out || 'hardware/fab');
  const exportsDir = path.resolve(root, a['step-dir'] || 'hardware/exports');
  fs.mkdirSync(fabDir, { recursive: true });
  fs.mkdirSync(exportsDir, { recursive: true });
  const r = await runWorker(root, exe.exe, 'export', { what, fabDir: cliPath(fabDir), exportsDir: cliPath(exportsDir), name, bomTsv: Boolean(a['bom-tsv']), cplTsv: Boolean(a['cpl-tsv']) }, { timeout: 300_000 });
  if (r.ok) {
    const onDisk = r.value.files.map((f) => ({ ...f, exists: f.path ? fs.existsSync(f.path) : false }));
    r.value.files = onDisk;
    const bad = onDisk.filter((f) => !f.ok || !f.exists);
    if (bad.length) return { ok: false, error: { code: 'EXPORT_INCOMPLETE', message: `${bad.length} export(s) failed`, details: onDisk }, value: r.value };
  }
  return r;
}

async function cmdBoardJson(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  let overlay = null;
  if (a.overlay) {
    try { overlay = JSON.parse(fs.readFileSync(path.resolve(root, a.overlay), 'utf8')); } catch (e) { return fail('BAD_OVERLAY', `Cannot read overlay ${a.overlay}: ${e.message}`); }
  }
  const r = await runWorker(root, exe.exe, 'board-json', { overlay }, { timeout: 120_000 });
  if (!r.ok) return r;
  const b = r.value;
  b.source.version = help(exe.exe).version;
  if (a['step-rel']) b.source.step = String(a['step-rel']);
  const outRel = a.out || 'enclosure/board.json';
  const abs = path.resolve(root, outRel);
  fs.mkdirSync(path.dirname(abs), { recursive: true });
  const problems = b._problems || [];
  delete b._problems;
  delete b._session; // the live session id is machine-local state, never part of the interface file
  fs.writeFileSync(abs, JSON.stringify(b, null, 2) + '\n');
  return okr({ out: path.relative(root, abs).replace(/\\/g, '/'), components: b.components.length, connectors: b.connectors.length, mountingHoles: b.mounting_holes.length, outlinePoints: b.outline.points.length, thickness: b.thickness, problems });
}

// ---------- schematic / pcb argument builders ----------
async function cmdSch(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  const sub = a._[1];
  const common = { board: a.board, page: a.page };
  switch (sub) {
    case 'place': {
      if (!a.lcsc || !a.designator || a.x === undefined || a.y === undefined) return fail('BAD_ARGS', 'sch place needs --lcsc C#### --designator R1 --x --y');
      let props; if (a.props) { try { props = JSON.parse(a.props); } catch { return fail('BAD_ARGS', '--props must be JSON'); } }
      return runWorker(root, exe.exe, 'sch-place', { ...common, lcsc: a.lcsc, designator: a.designator, x: num(a.x), y: num(a.y), rotation: num(a.rotation ?? 0), mirror: Boolean(a.mirror), properties: props });
    }
    case 'pins': return a.designator ? runWorker(root, exe.exe, 'sch-pins', { ...common, designator: a.designator }) : fail('BAD_ARGS', 'sch pins needs --designator');
    case 'wire': return (a.points && a.net) ? runWorker(root, exe.exe, 'sch-wire', { ...common, points: nums(a.points), net: a.net }) : fail('BAD_ARGS', 'sch wire needs --points x1,y1,x2,y2,... --net NET');
    case 'netflag': return (a.net && a.x !== undefined && a.y !== undefined) ? runWorker(root, exe.exe, 'sch-netflag', { ...common, type: a.type || 'power', net: a.net, x: num(a.x), y: num(a.y), rotation: num(a.rotation ?? 0) }) : fail('BAD_ARGS', 'sch netflag needs --type power|ground --net NET --x --y');
    case 'netlabel': return (a.net && a.x !== undefined && a.y !== undefined) ? runWorker(root, exe.exe, 'sch-netlabel', { ...common, net: a.net, x: num(a.x), y: num(a.y), rotation: num(a.rotation ?? 0) }) : fail('BAD_ARGS', 'sch netlabel needs --net NET --x --y');
    case 'drc': {
      const r = await runWorker(root, exe.exe, 'sch-drc', { ...common, heal: Boolean(a.heal) }, { timeout: 120_000 });
      if (r.ok && a.out) r.value.evidence = writeEvidence(root, a.out, { ...r.value, _session: undefined });
      return r;
    }
    case 'netlist': case 'bom': {
      if (!a.out) return fail('BAD_ARGS', `sch ${sub} needs --out <file>`);
      const r = await runWorker(root, exe.exe, 'sch-io', { ...common, kind: sub, name: a.name, bomType: a.csv ? 'csv' : 'xlsx' });
      if (!r.ok) return r;
      const abs = writeB64(r.value, a.out);
      return okr({ kind: sub, out: path.relative(root, abs).replace(/\\/g, '/'), bytes: fs.statSync(abs).size, ...(r.value.text ? { text: r.value.text.slice(0, 4000) } : {}) });
    }
    case 'save': return runWorker(root, exe.exe, 'sch-save', { ...common });
    default: return fail('BAD_COMMAND', `Unknown sch subcommand "${sub}"`, 'place|pins|wire|netflag|netlabel|drc|netlist|bom|save');
  }
}
async function cmdPcb(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  const sub = a._[1];
  const common = { board: a.board };
  switch (sub) {
    case 'outline': {
      let pts;
      if (a.rect) {
        const [x, y, w, h] = nums(a.rect);
        if (![x, y, w, h].every(Number.isFinite)) return fail('BAD_ARGS', '--rect x,y,w,h');
        const u = a.unit === 'mm' ? MM : 1;
        // Integer mil only: createPolygon() rejects fractional coordinates (validated on 4.1.148).
        const X = Math.round(x * u), Y = Math.round(y * u), W = Math.round(w * u), H = Math.round(h * u);
        // createPolygon() source format: x0, y0, 'L', x1, y1, ... (the 'L' segment code is mandatory)
        pts = [X, Y, 'L', X + W, Y, X + W, Y + H, X, Y + H, X, Y];
      } else if (a.points) {
        pts = nums(a.points).map((v) => Math.round(a.unit === 'mm' ? v * MM : v));
        if (pts.length < 8) return fail('BAD_ARGS', 'outline needs ≥ 3 points');
        if (pts[0] !== pts[pts.length - 2] || pts[1] !== pts[pts.length - 1]) pts = [...pts, pts[0], pts[1]]; // close
        pts = [pts[0], pts[1], 'L', ...pts.slice(2)];
      } else return fail('BAD_ARGS', 'pcb outline needs --rect x,y,w,h or --points x1,y1,...');
      return runWorker(root, exe.exe, 'pcb-outline', { ...common, points: pts }, { timeout: 120_000 });
    }
    case 'import': return runWorker(root, exe.exe, 'pcb-import', { ...common }, { timeout: 120_000 });
    case 'place': return (a.designator && a.x !== undefined && a.y !== undefined) ? runWorker(root, exe.exe, 'pcb-place', { ...common, designator: a.designator, x: Math.round(num(a.x) * (a.unit === 'mm' ? MM : 1)), y: Math.round(num(a.y) * (a.unit === 'mm' ? MM : 1)), rotation: a.rotation !== undefined ? num(a.rotation) : undefined, bottom: a.bottom !== undefined ? Boolean(a.bottom) : undefined, lock: a.lock }) : fail('BAD_ARGS', 'pcb place needs --designator --x --y');
    case 'components': return runWorker(root, exe.exe, 'pcb-components', { ...common, geometry: Boolean(a.geometry) });
    case 'autoroute': return runWorker(root, exe.exe, 'pcb-autoroute', { ...common, nets: listOf(a.nets), ignore: listOf(a.ignore) }, { timeout: 960_000 });
    case 'pour': {
      if (!a.net) return fail('BAD_ARGS', 'pcb pour needs --net NET [--layers top,bottom]');
      return runWorker(root, exe.exe, 'pcb-pour', { ...common, net: a.net, layers: listOf(a.layers || 'top'), rect: a.rect ? nums(a.rect).map((v) => (a.unit === 'mm' ? v * MM : v)) : null, fill: a.fill, silos: a.silos !== undefined ? Boolean(a.silos) : undefined, inset: a.inset !== undefined ? num(a.inset) : undefined }, { timeout: 120_000 });
    }
    case 'drc': {
      const r = await runWorker(root, exe.exe, 'pcb-drc', { ...common }, { timeout: 120_000 });
      if (r.ok) { r.value.gate = { passed: r.value.strictPassed === true && r.value.placement.componentsOutsideOutline.length === 0 && r.value.placement.outlineFound }; if (a.out) r.value.evidence = writeEvidence(root, a.out, { ...r.value, _session: undefined }); }
      return r;
    }
    case 'delete': return a.kind ? runWorker(root, exe.exe, 'pcb-delete', { ...common, kind: a.kind, id: a.id, layer: a.layer !== undefined ? num(a.layer) : undefined, net: a.net }) : fail('BAD_ARGS', 'pcb delete needs --kind polyline|pour|line|via [--id ID | --layer N] [--net NET]');
    case 'track': {
      if (!a.net || !a.points) return fail('BAD_ARGS', 'pcb track needs --net NET --points x0,y0,x1,y1,... [--layer 1] [--width 10]');
      let pts = nums(a.points).map((v) => Math.round(a.unit === 'mm' ? v * MM : v));
      pts = [pts[0], pts[1], 'L', ...pts.slice(2)];
      return runWorker(root, exe.exe, 'pcb-track', { ...common, net: a.net, layer: num(a.layer ?? 1), width: num(a.width ?? 10), points: pts });
    }
    case 'rebuild-pours': return runWorker(root, exe.exe, 'pcb-pour-rebuild', { ...common }, { timeout: 120_000 });
    case 'rules': {
      // pcb rules [--path "Physics.Via Size.viaSize.form"] [--set key=value,key=value]
      const op = a.set ? 'set' : 'get';
      const set = {};
      for (const s of listOf(a.set)) {
        const eq = s.indexOf('=');
        if (eq < 0) return fail('BAD_ARGS', '--set expects key=value pairs', 'example: --set viaOuterdiameterDefault=0.8,viaInnerdiameterDefault=0.3');
        const k = s.slice(0, eq).trim(), raw = s.slice(eq + 1).trim();
        set[k] = /^-?\d+(\.\d+)?$/.test(raw) ? Number(raw) : raw === 'true' ? true : raw === 'false' ? false : raw;
      }
      return runWorker(root, exe.exe, 'pcb-rules', { ...common, op, path: a.path, set }, { timeout: 60_000 });
    }
    case 'via-resize': {
      // pcb via-resize --diameter D [--hole H] [--net NET] [--unit mm]   (sizes are mil unless --unit mm)
      if (a.diameter === undefined) return fail('BAD_ARGS', 'pcb via-resize needs --diameter (mil, or mm with --unit mm)');
      const u = a.unit === 'mm' ? MM : 1;
      return runWorker(root, exe.exe, 'pcb-via-resize', { ...common, diameter: Math.round(num(a.diameter) * u * 100) / 100, hole: a.hole !== undefined ? Math.round(num(a.hole) * u * 100) / 100 : null, net: a.net, id: a.id }, { timeout: 120_000 });
    }
    case 'prune-stubs': return runWorker(root, exe.exe, 'pcb-prune-stubs', { ...common, dryRun: Boolean(a['dry-run']), maxDelete: num(a['max-delete'] ?? 200), tolerance: num(a.tolerance ?? 1) }, { timeout: 120_000 });
    case 'hole': {
      // --hole x,y,d[x,y,d,...] --d 3.2 --unit mm [--plated]
      const u = a.unit === 'mm' ? MM : 1;
      let holes = [];
      if (a.hole) {
        const v = nums(a.hole);
        for (let i = 0; i + 1 < v.length; i += a.d ? 2 : 3) holes.push({ x: v[i] * u, y: v[i + 1] * u, d: (a.d ? num(a.d) : v[i + 2]) * u, plated: Boolean(a.plated) });
      } else if (a.x !== undefined && a.y !== undefined) holes.push({ x: num(a.x) * u, y: num(a.y) * u, d: num(a.d ?? 3.2) * u, plated: Boolean(a.plated) });
      if (!holes.length) return fail('BAD_ARGS', 'pcb hole needs --x --y --d (mm with --unit mm) or --hole x,y,x,y,... --d');
      return runWorker(root, exe.exe, 'pcb-hole', { ...common, holes });
    }
    case 'save': return runWorker(root, exe.exe, 'pcb-save', { ...common });
    case 'screenshot': {
      if (!a.out) return fail('BAD_ARGS', 'pcb screenshot needs --out <file.png>');
      const r = await runWorker(root, exe.exe, 'pcb-screenshot', { ...common, zoom: a.zoom || 'board' });
      if (!r.ok) return r;
      const abs = writeB64(r.value, a.out);
      return okr({ out: path.relative(root, abs).replace(/\\/g, '/'), bytes: fs.statSync(abs).size });
    }
    default: return fail('BAD_COMMAND', `Unknown pcb subcommand "${sub}"`, 'outline|import|place|components|autoroute|pour|rebuild-pours|track|delete|hole|rules|via-resize|prune-stubs|drc|save|screenshot');
  }
}
async function cmdPart(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  const sub = a._[1];
  if (sub === 'lookup') return a.lcsc ? runWorker(root, exe.exe, 'part-lookup', { lcsc: a.lcsc, multi: Boolean(a.multi) }) : fail('BAD_ARGS', 'part lookup needs --lcsc C####');
  if (sub === 'search') return a.q ? runWorker(root, exe.exe, 'part-search', { q: a.q, limit: num(a.limit ?? 10) }) : fail('BAD_ARGS', 'part search needs --q "query"');
  return fail('BAD_COMMAND', `Unknown part subcommand "${sub}"`, 'lookup|search');
}
async function cmdProject(a) {
  const sub = a._[1];
  if (sub === 'create') return cmdProjectCreate(a);
  if (sub === 'info') {
    const exe = detectExe();
    if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
    const root = projectRoot(a['project-root']);
    const r = await runWorker(root, exe.exe, 'project-info', {});
    if (r.ok) r.value.meta = readLcedaProject(root);
    return r;
  }
  return fail('BAD_COMMAND', `Unknown project subcommand "${sub}"`, 'create|info');
}
// `run --file f.js` executes a user worker exactly like the built-in ones: the same prelude
// (--prelude project: helpers + project/board context; bare: helpers only; none: raw file).
function userWorkerCode(root, file, prelude) {
  const body = fs.readFileSync(path.resolve(root, file), 'utf8');
  if (prelude === 'none') return body;
  const bare = fs.readFileSync(path.join(WORKERS, '_bare.js'), 'utf8');
  if (prelude === 'bare') return `${bare}\n// ---- user worker: ${file} ----\n${body}`;
  const ctx = fs.readFileSync(path.join(WORKERS, '_context.js'), 'utf8');
  return `${bare}\n${ctx}\n// ---- user worker: ${file} ----\n${body}`;
}
async function cmdRun(a) {
  const exe = detectExe();
  if (!exe) return fail('CLI_UNAVAILABLE', 'EDA executable not found');
  const root = projectRoot(a['project-root']);
  if (!a.file) return fail('BAD_ARGS', 'run needs --file <script.js>');
  const prelude = a.prelude || 'project';
  if (!['project', 'bare', 'none'].includes(prelude)) return fail('BAD_ARGS', '--prelude must be project|bare|none');
  let args = {};
  if (a.args) { try { args = JSON.parse(a.args); } catch { return fail('BAD_ARGS', '--args must be a JSON object'); } }
  if (!fs.existsSync(path.resolve(root, a.file))) return fail('NOT_FOUND', `worker file not found: ${a.file}`);
  const code = userWorkerCode(root, a.file, prelude);
  const s = await withSession(root, exe.exe, {}); // ensureSession is async (may open a fresh session)
  if (s.ok === false) return s;
  return mapInvoke(invoke(exe.exe, s.sessionId, code, { args, timeout: num(a.timeout ?? 60_000) }));
}

// ---------- main ----------
const USAGE = [
  'doctor | api --search Q | api --class C --method M | api-format [--class C] [--search Q] (eprj3 file-format docs) | help',
  'open [--project <dir|.eprj3>] [--no-headless] | close [--destroy] | session',
  'project create --name N [--dir hardware/eda] [--force] [--description "..."] | project info',
  'part lookup --lcsc C#### [--multi] | part search --q "query" [--limit 10]',
  'sch place --lcsc C#### --designator R1 --x --y [--rotation 0] [--page P1] | sch pins --designator U1 | sch wire --points x1,y1,x2,y2,... --net NET',
  '     | sch netflag --type power|ground --net VCC --x --y | sch netlabel --net NET --x --y | sch drc [--heal] [--out f] | sch netlist --out f | sch bom --out f [--csv] | sch save',
  'pcb outline --rect x,y,w,h [--unit mm] | --points x1,y1,... | pcb import | pcb place --designator D --x --y [--unit mm] [--rotation 90] [--bottom] [--lock]',
  '     | pcb components [--geometry] | pcb autoroute [--nets A,B] [--ignore X] | pcb pour --net GND [--layers top,bottom] [--rect x,y,w,h --unit mm] [--fill solid]',
  '     | pcb rebuild-pours | pcb track --net NET --points x0,y0,x1,y1,... [--layer 1] [--width 10] [--unit mm] | pcb delete --kind polyline|pour|line|via [--id ID | --layer N]',
  '     | pcb rules [--path "Physics.Via Size.viaSize.form"] [--set key=value,...] | pcb via-resize --diameter 32 [--hole 12] [--net GND] [--unit mm] | pcb prune-stubs [--dry-run] [--max-delete 200]',
  '     | pcb hole --x --y --d D --unit mm [--plated] | --hole x,y,x,y,... --d D --unit mm | pcb drc [--out .pcb3d/evidence/pcb-drc.json] | pcb save | pcb screenshot --out f.png',
  'export --what gerber,bom,cpl,step,pdf --out hardware/fab [--bom-tsv] [--cpl-tsv] [--step-dir hardware/exports] [--name board] | board-json --out enclosure/board.json [--overlay f] [--step-rel hardware/exports/board.step] | run --file f.js [--args "{...}"] [--prelude project|bare|none] [--timeout 60000]',
  'global: --project-root <dir> (default: cwd) · --no-pretty (single-line JSON) · --board <name>',
].join('\n');
const argv = process.argv.slice(2);
const a = parseArgs(argv);
const cmd = a._[0];
const pretty = a.pretty !== false && !a['no-pretty']; // human-friendly by default; --no-pretty for machines
let result;
try {
  switch (cmd) {
    case 'help': result = okr({ usage: USAGE, units: { schematic: '10 mil', pcb: 'mil', note: 'commands accepting --unit mm convert internally' }, envelope: '{ ok:true, value } | { ok:false, error:{ code, message, hint? } }; exit 0/1; ok:true means the code ran, not that the design is correct' }); break;
    case 'doctor': result = cmdDoctor(a); break;
    case 'api': result = cmdApi(a); break;
    case 'api-format': result = cmdApiFormat(a); break;
    case 'open': result = await cmdOpen(a); break;
    case 'close': result = await cmdClose(a); break;
    case 'session': result = cmdSession(); break;
    case 'project': result = await cmdProject(a); break;
    case 'part': result = await cmdPart(a); break;
    case 'sch': result = await cmdSch(a); break;
    case 'pcb': result = await cmdPcb(a); break;
    case 'export': result = await cmdExport(a); break;
    case 'board-json': result = await cmdBoardJson(a); break;
    case 'run': result = await cmdRun(a); break;
    default:
      result = fail('USAGE', `Unknown command "${cmd ?? ''}"`, `${USAGE}\nrun \`help\` for the same text with ok:true`);
  }
} catch (e) {
  result = fail('INTERNAL', e && e.stack ? e.stack.split('\n').slice(0, 3).join(' | ') : String(e));
}
emit(result, pretty);
process.exit(result.ok ? 0 : 1);
