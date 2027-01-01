// pcb components — list components with placement and courtyard (from footprint geometry). Args: { geometry?: boolean }
const tabId = await __openPcb();
const comps = await eda.pcb_PrimitiveComponent.getAll();
const rows = [];
for (const c of comps) {
  const fp = c.getState_Footprint();
  const row = {
    designator: c.getState_Designator(), primitiveId: c.getState_PrimitiveId(),
    x: c.getState_X(), y: c.getState_Y(), rotation: c.getState_Rotation(), layer: c.getState_Layer(), side: c.getState_Layer() === 2 ? 'bottom' : 'top',
    footprint: fp && fp.name, lcsc: c.getState_SupplierId(), manufacturerId: c.getState_ManufacturerId(), addIntoBom: c.getState_AddIntoBom(),
    pads: (c.getState_Pads() || []).map((p) => ({ padNumber: p.padNumber, net: p.net })),
  };
  if (__A.geometry && fp && fp.uuid) {
    try { const g = await eda.lib_Footprint.getGeometry(fp.uuid, 'project'); if (g) row.bodyBBox = g.bodyBBox; } catch { /* optional */ }
  }
  rows.push(row);
}
return { count: rows.length, components: rows };
