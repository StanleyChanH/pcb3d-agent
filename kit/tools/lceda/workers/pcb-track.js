// pcb track — copper track polyline. Args: { net, layer: 1|2|..., points: [x0,y0,"L",x1,y1,...], width: mil }
const net = String(__A.net || '');
const layer = Number(__A.layer ?? 1);
const width = Number(__A.width ?? 10);
const raw = __A.points;
if (!Array.isArray(raw) || raw.length < 4) __fail('BAD_POINTS', 'points must be [x0,y0,"L",x1,y1,...] (integer mil)');
if (!Number.isFinite(layer) || !Number.isFinite(width) || width <= 0) __fail('BAD_ARGS', 'layer and width must be positive numbers (mil)');
const tabId = await __openPcb();
const poly = eda.pcb_MathPolygon.createPolygon(raw);
if (!poly) __fail('BAD_POINTS', 'createPolygon returned undefined', raw);
const line = await eda.pcb_PrimitivePolyline.create(net, layer, poly, width, false);
if (!line) __fail('TRACK_FAILED', 'pcb_PrimitivePolyline.create returned undefined');
return { trackId: line.getState_PrimitiveId(), net, layer, width, points: raw };
