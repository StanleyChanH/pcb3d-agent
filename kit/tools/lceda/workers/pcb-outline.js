// pcb outline — closed board outline on layer 11 (BOARD_OUTLINE). Args (mil unless Node converted):
// { points: [x1,y1,x2,y2,...] }  — the Node side closes the polygon and converts mm→mil.
const raw = __A.points;
if (!Array.isArray(raw) || raw.length < 8 || raw[2] !== 'L') __fail('BAD_POINTS', 'points must be [x0,y0,"L",x1,y1,...] (≥3 vertices, integer mil)');
const poly = eda.pcb_MathPolygon.createPolygon(raw);
if (!poly) __fail('BAD_POINTS', 'createPolygon returned undefined for the given points', raw);
const tabId = await __openPcb();
const line = await eda.pcb_PrimitivePolyline.create('', 11, poly, 10, false);
if (!line) __fail('OUTLINE_FAILED', 'pcb_PrimitivePolyline.create returned undefined (check that coordinates are integer mil)');
// NOTE: the object returned by create() does not expose getState_Polygon(); read it back instead.
const outlineId = line.getState_PrimitiveId();
await __sleep(500);
let imported = null;
try { imported = await eda.pcb_Document.importChanges(); } catch (e) { imported = 'import error: ' + e.message; }
const saved = await eda.pcb_Document.save().catch((e) => 'save error: ' + e.message);
const back = (await eda.pcb_PrimitivePolyline.getAll()).find((k) => k.getState_PrimitiveId() === outlineId);
return { outlineId, vertices: raw.filter((v) => typeof v === 'number').length / 2, layer: back ? back.getState_Layer() : 11, imported, saved: __toJson(saved) };
