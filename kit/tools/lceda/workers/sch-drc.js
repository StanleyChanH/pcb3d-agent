// sch drc — schematic DRC (verbose) with classified findings; optional auto-heal of broken
// device→footprint bindings (MISSDEVICE / MISSFOOTPRINT) via `replace` with the same device.
// Args: { heal?: boolean }
await __openPage();
const run = () => eda.sch_Drc.check(true, false, true);
const classify = (list) =>
  (Array.isArray(list) ? list : []).map((e) => ({
    type: e.type, rule: e.rule,
    primitives: (e.primitives || []).map((p) => ({ primitiveId: p.primitiveId, designator: p.designator, name: p.name })),
  }));
const summarize = (findings) => ({
  errors: findings.filter((f) => f.type === 'error' || f.type === 'fatalError').length,
  warnings: findings.filter((f) => f.type === 'warn').length,
  fatal: findings.filter((f) => f.type === 'fatalError').length,
  rules: [...new Set(findings.map((f) => f.rule))],
});
const RULE_NOTES = {
  SHOWDANDLING: 'Net with a single pin (dangling stub). Expected on stubs; connect another pin or remove the wire/net label.',
  CHECKFLOATPIN: 'Unconnected pin. Intentional NC pins may be left; everything else must be wired or marked no-connect.',
  MISSDEVICE: 'Component lost its device binding. Run with --heal (replaces the component with the same device).',
  MISSFOOTPRINT: 'Component has no footprint bound. Run with --heal or replace the part.',
  ATTRMATCHCODE: 'Supplier part number does not match the device attributes.',
};

const before = classify(await run());
const healed = [];
if (__A.heal) {
  const broken = before.filter((f) => f.rule === 'MISSDEVICE' || f.rule === 'MISSFOOTPRINT');
  const ids = [...new Set(broken.flatMap((f) => f.primitives.map((p) => p.primitiveId)))];
  for (const id of ids) {
    const comp = await eda.sch_SourcePrimitiveComponent.get({ ...__ctx, primitiveId: id });
    if (!comp || comp.ok === false) { healed.push({ primitiveId: id, ok: false, reason: 'get failed' }); continue; }
    const C = String((comp.value.properties || {})['Supplier Part'] || '').toUpperCase();
    const entry = { primitiveId: id, designator: comp.value.designator, lcsc: C || null, ok: false };
    if (!C) { entry.reason = 'component has no Supplier Part (LCSC) number'; healed.push(entry); continue; }
    const dev = await eda.lib_Device.getByLcscIds(C).catch(() => null);
    const d = Array.isArray(dev) ? dev[0] : dev;
    if (!d) { entry.reason = `device ${C} not found in library`; healed.push(entry); continue; }
    const r = await eda.sch_SourcePrimitiveComponent.replace({ ...__ctx, primitiveId: id, libraryUuid: d.libraryUuid, name: d.name });
    entry.ok = Boolean(r && r.ok);
    entry.error = r && r.ok ? undefined : r && r.error;
    healed.push(entry);
  }
  if (ids.length) {
    await __sleep(1200);
    await __persist();
    await __openPage();
  }
}
const after = classify(await run());
const strictPassed = await eda.sch_Drc.check(true, false, false);
return {
  page: pageName, schematic: schematicName, strictPassed: Boolean(strictPassed),
  before: { ...summarize(before), findings: before },
  after: { ...summarize(after), findings: after, notes: [...new Set(after.map((f) => f.rule))].map((r) => ({ rule: r, note: RULE_NOTES[r] || null })) },
  healed,
  semantics: 'strictPassed counts warnings as failures. Gate on after.errors === 0 and review warnings explicitly.',
};
