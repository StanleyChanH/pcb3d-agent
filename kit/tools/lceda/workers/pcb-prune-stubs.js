// pcb prune-stubs — remove autorouter debris: track segments with a free end, vias that connect
// copper on fewer than two layers, and dangling end segments of copper polylines (multi-segment
// tracks). Iterates until nothing changes. Args:
//   { tolerance?: mil (default 1), maxDelete?: number (default 200), dryRun?: boolean, layers?: [1,2] }
const tabId = await __openPcb();
const tol = Number(__A.tolerance ?? 1);
const maxDelete = Number(__A.maxDelete ?? 200);
const dryRun = Boolean(__A.dryRun);
const copperLayers = new Set(Array.isArray(__A.layers) && __A.layers.length ? __A.layers.map(Number) : [1, 2]);

function segDist(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const L2 = dx * dx + dy * dy;
  const t = L2 === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2));
  const ex = a[0] + t * dx - p[0], ey = a[1] + t * dy - p[1];
  return Math.hypot(ex, ey);
}

async function snapshot() {
  const lines = (await eda.pcb_PrimitiveLine.getAll()).filter((l) => copperLayers.has(l.getState_Layer())).map((l) => ({ id: l.getState_PrimitiveId(), sx: l.getState_StartX(), sy: l.getState_StartY(), ex: l.getState_EndX(), ey: l.getState_EndY(), layer: l.getState_Layer(), net: l.getState_Net(), w: l.getState_LineWidth() }));
  const vias = (await eda.pcb_PrimitiveVia.getAll()).map((v) => ({ id: v.getState_PrimitiveId(), x: v.getState_X(), y: v.getState_Y(), r: v.getState_Diameter() / 2, net: v.getState_Net() }));
  const pads = (await eda.pcb_PrimitivePad.getAll()).map((p) => {
    const sh = p.getState_Pad();
    let w = 0, h = 0;
    if (Array.isArray(sh)) { for (const n of sh.slice(1)) { if (typeof n === 'number') { if (!w) w = n; else if (!h) h = n; } } }
    const layer = p.getState_Layer();
    return { id: p.getState_PrimitiveId(), x: p.getState_X(), y: p.getState_Y(), r: Math.max(w || 0, h || 0) / 2 + tol, layer, multi: !copperLayers.has(layer), net: p.getState_Net() };
  });
  // copper polylines (multi-segment tracks) — connectors; only straight ('L') polylines are trimmable
  const polys = [];
  for (const p of await eda.pcb_PrimitivePolyline.getAll()) {
    const layer = p.getState_Layer();
    if (!copperLayers.has(layer)) continue;
    const src = p.getState_Polygon().getSource();
    const pts = [];
    const codes = [];
    for (let i = 0; i < src.length; i++) {
      if (typeof src[i] === 'number') { pts.push([src[i], src[i + 1]]); i++; } else codes.push(src[i]);
    }
    // source format: [x0, y0, 'L', x1, y1, x2, y2, …] — one segment code after the first vertex applies to
    // every following segment (validated on 4.1.148); anything with arcs ('A') is left alone
    polys.push({ id: p.getState_PrimitiveId(), layer, net: p.getState_Net(), pts, trimmable: codes.length >= 1 && codes.length <= pts.length - 1 && codes.every((c) => c === 'L'), w: p.getState_LineWidth() });
  }
  const polySegs = [];
  for (const p of polys) for (let i = 0; i + 1 < p.pts.length; i++) polySegs.push({ id: p.id, sx: p.pts[i][0], sy: p.pts[i][1], ex: p.pts[i + 1][0], ey: p.pts[i + 1][1], layer: p.layer, net: p.net, poly: true });
  return { lines, vias, pads, polys, polySegs };
}

function touchesPad(pt, layer, pads) {
  for (const p of pads) {
    if (!p.multi && p.layer !== layer) continue;
    if (Math.hypot(pt[0] - p.x, pt[1] - p.y) <= p.r) return true;
  }
  return false;
}

function touchesSegment(pt, self, segs) {
  for (const g of segs) {
    if (g.id === self.id || g.layer !== self.layer) continue;
    if (segDist(pt, [g.sx, g.sy], [g.ex, g.ey]) <= tol) return true;
  }
  return false;
}

function toPolygonSource(pts) {
  const out = [pts[0][0], pts[0][1]];
  for (let i = 1; i < pts.length; i++) out.push('L', pts[i][0], pts[i][1]);
  return out;
}

const rounds = [];
let totalLines = 0, totalVias = 0, totalTrims = 0;
for (let round = 0; round < 25; round++) {
  const { lines, vias, pads, polys, polySegs } = await snapshot();
  const viaAt = (pt) => vias.find((v) => Math.hypot(pt[0] - v.x, pt[1] - v.y) <= v.r + tol);
  const segs = [...lines, ...polySegs];
  // 1) vias connected on fewer than two layers
  const deadVias = [];
  for (const v of vias) {
    const layersHit = new Set();
    for (const g of segs) {
      const d = (pt) => Math.hypot(pt[0] - v.x, pt[1] - v.y) <= v.r + tol;
      if (d([g.sx, g.sy]) || d([g.ex, g.ey]) || segDist([v.x, v.y], [g.sx, g.sy], [g.ex, g.ey]) <= v.r + tol) layersHit.add(g.layer);
    }
    for (const p of pads) if (p.multi && Math.hypot(p.x - v.x, p.y - v.y) <= p.r) { layersHit.add(1); layersHit.add(2); }
    if (layersHit.size < 2) deadVias.push(v);
  }
  // 2) segments with a free end. Slivers shorter than the tolerance are deleted first and never count as
  //    connections (an autorouter sliver whose two ends both touch the same point props up a dead chain).
  const len = (g) => Math.hypot(g.ex - g.sx, g.ey - g.sy);
  const degenerate = lines.filter((g) => len(g) < Math.max(tol, 1));
  const solids = lines.filter((g) => len(g) >= Math.max(tol, 1));
  const connectors = [...solids, ...polySegs];
  const stubLines = degenerate.map((g) => ({ ...g, freeEnds: [[g.sx, g.sy], [g.ex, g.ey]] }));
  for (const g of solids) {
    const ends = [[g.sx, g.sy], [g.ex, g.ey]];
    const free = ends.filter((pt) => !touchesSegment(pt, g, connectors) && !viaAt(pt) && !touchesPad(pt, g.layer, pads));
    if (free.length) stubLines.push({ ...g, freeEnds: free });
  }
  // 3) dangling end segments of polylines (spurs): drop the outer vertex when the end touches nothing else
  const trims = [];
  for (const p of polys) {
    if (!p.trimmable || p.pts.length < 2) continue;
    const others = connectors.filter((s) => s.id !== p.id);
    const n = p.pts.length;
    const freeStart = !touchesSegment(p.pts[0], { id: '__poly_end__', layer: p.layer }, others) && !viaAt(p.pts[0]) && !touchesPad(p.pts[0], p.layer, pads);
    const freeEnd = !touchesSegment(p.pts[n - 1], { id: '__poly_end__', layer: p.layer }, others) && !viaAt(p.pts[n - 1]) && !touchesPad(p.pts[n - 1], p.layer, pads);
    let pts = p.pts.map((q) => [q[0], q[1]]);
    let dropped = null;
    if (freeEnd && n >= 2) { dropped = ['end', pts[n - 1]]; pts = pts.slice(0, n - 1); }
    else if (freeStart && n >= 2) { dropped = ['start', pts[0]]; pts = pts.slice(1); }
    if (dropped) trims.push({ id: p.id, net: p.net, layer: p.layer, dropped, before: p.pts, after: pts });
  }
  if (!deadVias.length && !stubLines.length && !trims.length) break;
  if (totalLines + stubLines.length > maxDelete || totalVias + deadVias.length > maxDelete) {
    __fail('TOO_MANY', `pruning would delete more than maxDelete=${maxDelete} primitives`, { round, stubLines: stubLines.length, deadVias: deadVias.length });
  }
  rounds.push({
    round,
    stubLines: stubLines.map((s) => ({ id: s.id, net: s.net, layer: s.layer, from: [s.sx, s.sy], to: [s.ex, s.ey] })),
    deadVias: deadVias.map((v) => ({ id: v.id, net: v.net, x: v.x, y: v.y })),
    polylineTrims: trims.map((t) => ({ id: t.id, net: t.net, layer: t.layer, dropped: t.dropped })),
  });
  totalLines += stubLines.length;
  totalVias += deadVias.length;
  totalTrims += trims.length;
  if (dryRun) break; // one round is enough for a report
  if (stubLines.length) await eda.pcb_PrimitiveLine.delete(stubLines.map((s) => s.id));
  if (deadVias.length) await eda.pcb_PrimitiveVia.delete(deadVias.map((v) => v.id));
  for (const t of trims) {
    const poly = eda.pcb_MathPolygon.createPolygon(toPolygonSource(t.after));
    if (!poly) __fail('BAD_POINTS', 'createPolygon failed for the trimmed polyline', t.after);
    await eda.pcb_PrimitivePolyline.modify(t.id, { polygon: poly });
  }
}
const saved = dryRun ? 'dry-run' : await eda.pcb_Document.save().catch((e) => 'save error: ' + e.message);
const after = await snapshot();
return {
  dryRun, deletedLines: totalLines, deletedVias: totalVias, trimmedPolylines: totalTrims, rounds,
  remaining: { lines: after.lines.length, vias: after.vias.length, polylines: after.polys.length },
  saved: __toJson(saved),
  note: 'A free end touches no other segment (line or copper polyline), via or pad on its layer. Run `pcb drc` afterwards: a deleted route shows up as "No Connection".',
};
