// pcb hole — mounting hole as a free NPTH (or plated) pad on the multi-layer. Args: { holes: [{x,y,d,plated?}], }
// x, y, d in mil (Node converts mm). Default: non-plated, pad = hole diameter.
const tabId = await __openPcb();
const holes = Array.isArray(__A.holes) ? __A.holes : [];
if (!holes.length) __fail('BAD_ARGS', 'holes must be a non-empty array of {x,y,d}');
const created = [];
for (const h of holes) {
  const x = Math.round(Number(h.x)), y = Math.round(Number(h.y)), d = Math.round(Number(h.d));
  if (![x, y, d].every(Number.isFinite) || d <= 0) __fail('BAD_ARGS', 'hole x/y/d must be positive numbers (mil)');
  const plated = Boolean(h.plated);
  const pad = await eda.pcb_PrimitivePad.create(12, String(h.number ?? `${x}_${y}`), x, y, 0, ['ELLIPSE', d, d], h.net || '', ['ROUND', d], 0, 0, 0, plated, 0);
  if (!pad) __fail('HOLE_FAILED', `pad create returned undefined for ${x},${y}`);
  created.push({ x, y, d, plated, padId: pad.getState_PrimitiveId() });
}
await __sleep(300);
const saved = await eda.pcb_Document.save().catch((e) => 'save error: ' + e.message);
return { holes: created, saved: __toJson(saved) };
