// sch wire — orthogonal wire segments. Args: { points: "x1,y1,x2,y2,..." | [..], net, label? }
// Endpoints must equal pin coordinates EXACTLY (never round). T-junctions require splitting wires.
const raw = Array.isArray(__A.points) ? __A.points : String(__A.points || '').split(',').map((s) => Number(s.trim()));
if (raw.length < 4 || raw.length % 2 !== 0 || raw.some((n) => !Number.isFinite(n))) __fail('BAD_POINTS', 'points must be x1,y1,x2,y2,... (even count, numbers)');
const net = String(__A.net || '').trim();
const res = __must(await eda.sch_SourcePrimitiveWire.add({ ...__ctx, line: raw, ...(net ? { net } : {}) }), 'wire add');
const segments = [];
for (let i = 0; i + 3 < raw.length; i += 2) {
  const [x1, y1, x2, y2] = [raw[i], raw[i + 1], raw[i + 2], raw[i + 3]];
  if (x1 !== x2 && y1 !== y2) __fail('NOT_ORTHOGONAL', `Segment ${i / 2} is diagonal (${x1},${y1})→(${x2},${y2}); split it into orthogonal segments`);
  segments.push({ x1, y1, x2, y2 });
}
return { primitiveId: res.primitiveId, net: res.net || net || null, segments, page: pageName };
