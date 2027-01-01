// pcb drc — flat violation list via checkDetailed() + boolean gate + placement sanity that the
// native DRC does NOT cover (components outside the board outline). Args: {}
const tabId = await __openPcb();
const d = await eda.pcb_Drc.checkDetailed();
const strictPassed = await eda.pcb_Drc.check(true, false, false);

// outline bbox (layer 11)
const lines = await eda.pcb_PrimitivePolyline.getAll();
const outlinePts = [];
let curved = false;
for (const l of lines.filter((k) => k.getState_Layer() === 11)) {
  const src = l.getState_Polygon().getSource();
  for (let i = 0; i < src.length; i++) {
    if (typeof src[i] === 'number' && typeof src[i + 1] === 'number') outlinePts.push([src[i], src[i + 1]]); // 'L' codes skipped
    else if (typeof src[i] === 'string' && src[i] !== 'L') curved = true;
  }
}
const bbox = outlinePts.length ? { minX: Math.min(...outlinePts.map((p) => p[0])), minY: Math.min(...outlinePts.map((p) => p[1])), maxX: Math.max(...outlinePts.map((p) => p[0])), maxY: Math.max(...outlinePts.map((p) => p[1])) } : null;
const inside = (x, y) => bbox && x >= bbox.minX && x <= bbox.maxX && y >= bbox.minY && y <= bbox.maxY;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const outside = comps.filter((c) => !inside(c.getState_X(), c.getState_Y())).map((c) => ({ designator: c.getState_Designator(), x: c.getState_X(), y: c.getState_Y() }));

const violations = (d && Array.isArray(d.violations) ? d.violations : []).map((v) => ({
  rule: v.ruleName, type: v.errorType, layerIds: v.layerIds, position: v.position,
  obj1: v.obj1, obj1Type: v.obj1Type, obj2: v.obj2, obj2Type: v.obj2Type, minDistance: v.minDistance, clearance: v.clearance,
}));
return {
  state: d && d.state, strictPassed: Boolean(strictPassed), violationCount: violations.length,
  violations,
  placement: { outlineBBox_mil: bbox, outlineCurved: curved, componentsOutsideOutline: outside, outlineFound: Boolean(bbox) },
  semantics: 'Gate: strictPassed === true AND placement.componentsOutsideOutline.length === 0. Units: mil.',
};
