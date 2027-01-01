// pcb pour — copper pour on a net over a rectangle (or the whole board outline). Args:
// { net, layers: ["top","bottom"], rect?: [x,y,w,h] (mil) , fill?: "solid"|"45grid"|"90grid" }
const net = String(__A.net || '').trim();
if (!net) __fail('BAD_NET', 'Missing --net');
const layers = Array.isArray(__A.layers) && __A.layers.length ? __A.layers : ['top'];
const layerId = { top: 1, bottom: 2, in1: 15, in2: 16, in3: 17, in4: 18 };
const tabId = await __openPcb();
let rect = Array.isArray(__A.rect) ? __A.rect.map(Number) : null;
if (!rect) {
  // default: bounding box of the board outline
  const lines = await eda.pcb_PrimitivePolyline.getAll();
  const outline = lines.filter((l) => l.getState_Layer() === 11);
  if (!outline.length) __fail('NO_OUTLINE', 'No board outline on layer 11; pass --rect or draw the outline first');
  const xs = [], ys = [];
  for (const l of outline) {
    const src = l.getState_Polygon().getSource();
    for (let i = 0; i < src.length; i++) {
      if (typeof src[i] === 'number') { xs.push(src[i]); ys.push(src[i + 1]); i++; } // skip 'L'/'A'/'R' segment codes
    }
  }
  rect = [Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)];
  // inset from the board outline so the pour border never coincides with it. 16 mil keeps the filled
  // copper (border minus half the 10 mil line width) ≥ 0.28 mm from the edge (JLC copper-to-edge 0.2 mm).
  const inset = Number(__A.inset ?? 16);
  rect = [rect[0] + inset, rect[1] + inset, rect[2] - 2 * inset, rect[3] - 2 * inset];
}
// fillMethod enum values are lowercase ('solid' | '45grid' | '90grid'); uppercase is rejected silently.
const fill = ['solid', '45grid', '90grid'].includes(String(__A.fill)) ? String(__A.fill) : 'solid';
const created = [];
for (const name of layers) {
  const id = layerId[name];
  if (!id) __fail('BAD_LAYER', `Unknown layer "${name}"`, Object.keys(layerId));
  // The border MUST be an explicit closed vertex list: createPolygon(['R', x, y, w, h, …]) (the doc example)
  // produces a border the fill engine never fills — rebuildAllCopperRegions() returns nothing for it
  // (validated on 4.1.148 with 5 borders on the board).
  const [x, y, w, h] = rect.map((v) => Math.round(v));
  const polygon = eda.pcb_MathPolygon.createPolygon([x, y, 'L', x + w, y, x + w, y + h, x, y + h, x, y]);
  if (!polygon) __fail('BAD_POINTS', 'createPolygon returned undefined for the pour border', rect);
  // Islands not connected to the net are removed by default: with silos preserved the native DRC reports
  // every island as "No Connection" on a Copper Region (validated on 4.1.148). Pass silos:true to keep them.
  const silos = __A.silos === undefined ? false : Boolean(__A.silos);
  const pour = await eda.pcb_PrimitivePour.create(net, id, polygon, fill, silos, `${net}_${name}`, 0, 10, false);
  created.push({ layer: name, layerId: id, primitiveId: pour.getState_PrimitiveId() });
}
const poured = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
await __sleep(1500);
const poured2 = (await eda.pcb_PrimitivePour.rebuildAllCopperRegions()) || poured;
const pouredList = Array.isArray(poured2) ? poured2 : [];
return {
  net, rect, fill, pours: created, pouredRegions: pouredList.length,
  pouredNote: pouredList.length ? 'fill present' : 'no fill produced — check that the pour net exists on the PCB and the board is inside the pour rect',
};
