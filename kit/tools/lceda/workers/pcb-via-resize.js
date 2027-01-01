// pcb via resize — change diameter (and optionally hole) of existing vias: all, one net, or one id.
// Args: { diameter: mil, hole?: mil, net?: string, id?: string }
const tabId = await __openPcb();
const diameter = Number(__A.diameter);
const hole = __A.hole === undefined || __A.hole === null ? null : Number(__A.hole);
if (!Number.isFinite(diameter) || diameter <= 0) __fail('BAD_ARGS', 'diameter must be a positive number (mil)');
if (hole !== null && (!Number.isFinite(hole) || hole <= 0 || hole >= diameter)) __fail('BAD_ARGS', 'hole must be positive and smaller than diameter (mil)');
const vias = await eda.pcb_PrimitiveVia.getAll();
const target = __A.id ? vias.filter((v) => v.getState_PrimitiveId() === __A.id) : __A.net ? vias.filter((v) => v.getState_Net() === __A.net) : vias;
if (!target.length) __fail('NOT_FOUND', 'no via matches', { id: __A.id || null, net: __A.net || null, total: vias.length });
const changed = [];
for (const v of target) {
  const id = v.getState_PrimitiveId();
  const prop = { diameter };
  if (hole !== null) prop.holeDiameter = hole;
  await eda.pcb_PrimitiveVia.modify(id, prop);
  const fresh = await eda.pcb_PrimitiveVia.get(id);
  changed.push({ id, net: v.getState_Net(), x: v.getState_X(), y: v.getState_Y(), diameterBefore: v.getState_Diameter(), holeBefore: v.getState_HoleDiameter(), diameter: fresh.getState_Diameter(), hole: fresh.getState_HoleDiameter() });
}
const saved = await eda.pcb_Document.save().catch((e) => 'save error: ' + e.message);
return {
  count: changed.length, net: __A.net || null, vias: changed, saved: __toJson(saved),
  annularRingMm: changed.length ? (changed[0].diameter - changed[0].hole) / 2 * 0.0254 : null,
  note: 'Annular ring = (diameter − hole)/2; JLC 2-layer 1 oz minimum 0.18 mm, recommended 0.25 mm (rules/jlc-capabilities.yaml). gerber_check.py verifies it from the export.',
};
