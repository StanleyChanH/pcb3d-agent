// board-json — generate the PCB → enclosure interface (enclosure/board.json) from the live PCB.
// Output units: mm, origin = PCB origin, Y up (EDA mil → mm × 0.0254). Args: { overlay?: object }
const MM = 0.0254;
const tabId = await __openPcb();
const r2 = (v) => Math.round(v * 1000) / 1000;
const toMm = (v) => r2(v * MM);
const problems = [];

// ---- outline (layer 11 polylines) ----
const lines = await eda.pcb_PrimitivePolyline.getAll();
const outlineLoops = [];
let curvedOutline = false;
for (const l of lines.filter((k) => k.getState_Layer() === 11)) {
  const src = l.getState_Polygon().getSource();
  const pts = [];
  for (let i = 0; i < src.length; i++) {
    const t = src[i];
    if (typeof t === 'number') { pts.push([t, src[i + 1]]); i++; }
    else if (typeof t === 'string' && t !== 'L') curvedOutline = true;
  }
  if (pts.length >= 2) outlineLoops.push(pts);
}
if (!outlineLoops.length) __fail('NO_OUTLINE', 'No board outline on layer 11. Draw it with `pcb outline` first.');
if (outlineLoops.length > 1) problems.push({ severity: 'warning', msg: `${outlineLoops.length} outline polylines found; using the largest loop as the outline, the rest as cutouts` });
const area = (pts) => Math.abs(pts.reduce((s, p, i) => { const q = pts[(i + 1) % pts.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0)) / 2;
outlineLoops.sort((a, b) => area(b) - area(a));
const main = outlineLoops[0];
const closeLoop = (pts) => (pts.length > 1 && pts[0][0] === pts[pts.length - 1][0] && pts[0][1] === pts[pts.length - 1][1] ? pts : [...pts, pts[0]]);
const outlineMm = closeLoop(main).map(([x, y]) => [toMm(x), toMm(y)]);
const cutoutsMm = outlineLoops.slice(1).map((l) => closeLoop(l).map(([x, y]) => [toMm(x), toMm(y)]));
if (curvedOutline) problems.push({ severity: 'warning', msg: 'Outline contains arcs/circles; they were sampled as their vertex points. Verify curved regions manually.' });

// ---- stackup ----
let thicknessMm = 1.6, copperLayers = 2, stackLayers = null;
try {
  const st = await eda.pcb_Layer.getStackup();
  if (st && st.totalThickness) thicknessMm = r2(st.totalThickness * (st.unit === 'mil' ? MM : st.unit === 'mm' ? 1 : MM));
  stackLayers = (st.layers || []).map((l) => ({ id: l.layerId, name: l.layerName, type: l.layerType, kind: l.kind, thicknessMm: r2(l.thickness * MM) }));
  copperLayers = stackLayers.filter((l) => l.kind === 'copper').length;
} catch (e) { problems.push({ severity: 'info', msg: 'getStackup failed; thickness assumed 1.6 mm' }); }

// ---- pads → mounting holes ----
const comps = await eda.pcb_PrimitiveComponent.getAll();
const compById = new Map(comps.map((c) => [c.getState_PrimitiveId(), c]));
const mountingHoles = [];
try {
  const padIds = await eda.pcb_PrimitivePad.getAllPrimitiveId();
  const pads = await eda.pcb_PrimitivePad.get(padIds);
  for (const p of pads || []) {
    let hole = null;
    try { hole = p.getState_Hole(); } catch { hole = null; }
    // hole shape: number | ['ROUND', d] | ['OVAL', w, h] | {diameter|d|holeDiameter}
    let dMil = null;
    if (typeof hole === 'number') dMil = hole;
    else if (Array.isArray(hole)) dMil = hole[0] === 'OVAL' ? Math.min(Number(hole[1]), Number(hole[2])) : Number(hole[1]);
    else if (hole && typeof hole === 'object') dMil = Number(hole.diameter ?? hole.holeDiameter ?? hole.d ?? NaN);
    if (!dMil || !Number.isFinite(dMil)) continue;
    const plated = Boolean(p.getState_Metallization());
    const dMm = r2(dMil * MM);
    const parent = compById.get(p.getState_ParentComponentPrimitiveId ? p.getState_ParentComponentPrimitiveId() : '');
    // NPTH of any size, or plated holes ≥ 2.5 mm, are mounting-hole candidates
    if (!plated || dMm >= 2.5) {
      mountingHoles.push({ designator: parent ? parent.getState_Designator() : null, x: toMm(p.getState_X()), y: toMm(p.getState_Y()), d: dMm, plated, padNumber: p.getState_PadNumber() });
    }
  }
} catch (e) { problems.push({ severity: 'warning', msg: 'pad scan failed: ' + (e && e.message) }); }

// ---- components ----
const HEURISTIC = [
  [/USB|TYPE-C|TYPEC/i, 3.3], [/HEADER|PIN|2\.54|HDR/i, 8.5], [/SOD|SOT-23|SOT23/i, 1.1], [/SOT-23-5|SOT-23-6|SOT23-5|SOT23-6|SOT-223/i, 1.8],
  [/QFN|DFN|LQFP|TQFP|SOP|SSOP|MSOP|TSSOP/i, 1.0], [/0201|0402/i, 0.35], [/0603/i, 0.6], [/0805/i, 0.8], [/1206/i, 0.9], [/2512|2010/i, 1.0],
  [/MODULE|ESP32|ESP-|NRF|BLE/i, 2.8], [/BATTERY|BAT|CR1220|CR2032|18650/i, 5.0], [/RELAY|TRIGGER/i, 15], [/TO-220|TO220/i, 10],
];
const kindOf = (des, fp, mpn) => {
  const s = `${des} ${fp || ''} ${mpn || ''}`.toUpperCase();
  if (/^J|^CN|^P\d|^CON/.test(des) || /USB|HEADER|HDR|CONN|JST|PIN|TERMINAL|DC|AUDIO|JACK|SD|SIM|TYPE-C|TYPEC/i.test(s)) return 'connector';
  if (/^SW/.test(des) || /BUTTON|SW-|KEY/i.test(s)) return 'button';
  if (/^H|^MH|^MK/.test(des) || /HOLE|MOUNT|MOUNTING/i.test(s)) return 'mechanical';
  if (/ANT|ANTENNA|RF/i.test(s)) return 'antenna';
  if (/LCD|OLED|DISPLAY|TFT/i.test(s)) return 'display';
  if (/^Y|^X|CRYSTAL|OSC|XTAL|HC-49|3225/i.test(s)) return 'crystal';
  if (/^L\d|INDUCTOR|POWER-INDUCTOR/i.test(s)) return 'passive';
  if (/^D|^LED|^Q|^VT/i.test(des)) return 'passive';
  if (/^R|^C|^RN|^RV|^F|^FB|^TVS/i.test(des)) return 'passive';
  if (/REG|LDO|BUCK|charger|charger|POWER|pmic|ldo|dcdc/i.test(s)) return 'power';
  if (/MODULE|ESP32|NRF|WIFI|BLE|STM32|CH32|ESP-/i.test(s)) return 'module';
  if (/^U|^IC|^MCU|^IC\d/i.test(des)) return /MODULE|ESP32|NRF|WIFI|BLE/i.test(s) ? 'module' : 'mcu';
  if (/SENSOR|IMU|ACC|GYRO|MAG|BARO|TEMP|HUMIDITY|MIC/i.test(s)) return 'sensor';
  return 'other';
};
const transformBBox = (bb, c) => {
  const rot = ((c.getState_Rotation() % 360) + 360) % 360;
  const bottom = c.getState_Layer() === 2;
  const corners = [[bb.minX, bb.minY], [bb.maxX, bb.minY], [bb.maxX, bb.maxY], [bb.minX, bb.maxY]].map(([x, y]) => {
    let px = bottom ? -x : x, py = y; // bottom side mirrors X
    const rad = (rot * Math.PI) / 180;
    const rx = px * Math.cos(rad) - py * Math.sin(rad), ry = px * Math.sin(rad) + py * Math.cos(rad);
    return [rx + c.getState_X(), ry + c.getState_Y()];
  });
  const xs = corners.map((p) => p[0]), ys = corners.map((p) => p[1]);
  return { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) };
};
const components = [];
for (const c of comps) {
  const des = c.getState_Designator();
  const fp = c.getState_Footprint();
  const props = c.getState_OtherProperty() || {};
  let bb = null;
  try { if (fp && fp.uuid) { const g = await eda.lib_Footprint.getGeometry(fp.uuid, 'project'); if (g) bb = g.fullBBox || g.bodyBBox; } } catch { bb = null; }
  if (!bb) { problems.push({ severity: 'warning', msg: `No footprint geometry for ${des}; bbox = anchor point` }); bb = { minX: 0, minY: 0, maxX: 0, maxY: 0 }; }
  const t = transformBBox(bb, c);
  const mpn = c.getState_ManufacturerId();
  const kind = kindOf(des, fp && fp.name, mpn);
  let height = null, heightSource = 'unknown';
  const hp = props.Height ?? props.height ?? props['Height'];
  if (hp !== undefined && hp !== null && hp !== '' && !Number.isNaN(Number(hp))) {
    const hv = Number(hp); height = r2(hv > 20 ? hv * MM : hv); // values > 20 are treated as mil
    heightSource = 'property';
  } else {
    const key = `${fp && fp.name} ${mpn || ''}`;
    const hit = HEURISTIC.find(([re]) => re.test(key));
    if (hit) { height = hit[1]; heightSource = 'heuristic'; }
  }
  components.push({
    designator: des, lcsc: c.getState_SupplierId() || props['Supplier Part'] || null, manufacturerPart: mpn || null,
    footprint: fp ? fp.name : null, kind, side: c.getState_Layer() === 2 ? 'bottom' : 'top',
    center: [toMm(c.getState_X()), toMm(c.getState_Y())], rotation: c.getState_Rotation(),
    bbox: { min: [toMm(t.minX), toMm(t.minY)], max: [toMm(t.maxX), toMm(t.maxY)] }, height, height_source: heightSource,
    addIntoBom: c.getState_AddIntoBom(),
  });
}

// ---- connectors at board edges ----
const ob = { minX: Math.min(...outlineMm.map((p) => p[0])), maxX: Math.max(...outlineMm.map((p) => p[0])), minY: Math.min(...outlineMm.map((p) => p[1])), maxY: Math.max(...outlineMm.map((p) => p[1])) };
const EDGE_TOL = 1.0;
const connectors = [];
for (const k of components.filter((x) => x.kind === 'connector' || x.kind === 'button' || x.kind === 'display')) {
  const [minX, minY] = k.bbox.min, [maxX, maxY] = k.bbox.max;
  const dist = { left: minX - ob.minX, right: ob.maxX - maxX, bottom: minY - ob.minY, top: ob.maxY - maxY };
  const edge = Object.entries(dist).sort((a, b) => a[1] - b[1])[0];
  if (edge[1] <= EDGE_TOL) {
    connectors.push({ designator: k.designator, type: k.kind === 'connector' ? 'port' : k.kind, edge: edge[0], center: k.center, size: [r2(maxX - minX), r2(maxY - minY)], depth: k.height, distanceToEdgeMm: r2(edge[1]) });
  }
}
// antenna keepouts
const keepouts = components.filter((k) => k.kind === 'antenna' || /ANT/i.test(k.designator)).map((k) => ({
  name: `antenna_${k.designator}`, bbox: { min: [r2(k.bbox.min[0] - 5), r2(k.bbox.min[1] - 5)], max: [r2(k.bbox.max[0] + 5), r2(k.bbox.max[1] + 5)] }, note: '5 mm keep-out around antenna; no copper, no enclosure wall in the radiation direction',
}));

// free pads carry no designator: number them H1..Hn so the enclosure tools can reference them
mountingHoles.forEach((h, i) => { if (!h.designator) h.designator = `H${i + 1}`; });
const out = {
  schema: 'pcb3d/board.v1', units: 'mm',
  source: { eda: 'lceda-pro', version: null, project: __cur.friendlyName, board: board.name, exported_at: new Date().toISOString(), step: null },
  outline: { closed: true, points: outlineMm, cutouts: cutoutsMm },
  thickness: thicknessMm, copperLayers, stackup: stackLayers,
  mounting_holes: mountingHoles, components, connectors, keepouts,
  _problems: problems,
};
// ---- overlay merge (heights, connector edges, cutout sizes, extra keepouts) ----
if (__A.overlay && typeof __A.overlay === 'object') {
  const ov = __A.overlay;
  for (const o of Array.isArray(ov.components) ? ov.components : []) {
    const k = out.components.find((x) => x.designator === o.designator); if (!k) continue;
    for (const f of ['height', 'height_source', 'kind']) if (o[f] !== undefined) k[f] = o[f];
  }
  for (const o of Array.isArray(ov.connectors) ? ov.connectors : []) {
    const k = out.connectors.find((x) => x.designator === o.designator);
    if (k) Object.assign(k, o); else out.connectors.push(o);
  }
  for (const o of Array.isArray(ov.keepouts) ? ov.keepouts : []) out.keepouts.push(o);
}
return out;
