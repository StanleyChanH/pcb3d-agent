// sch netlabel — net label on a wire. Args: { net, x, y, rotation? }
const net = String(__A.net || '').trim();
const x = Number(__A.x), y = Number(__A.y);
if (!net) __fail('BAD_NET', 'Missing --net');
if (!Number.isFinite(x) || !Number.isFinite(y)) __fail('BAD_COORD', 'x/y must be numbers');
const value = __must(
  await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...__ctx, net, x, y, rotation: Number(__A.rotation ?? 0) }),
  'addNetLabel',
);
return { value: __toJson(value), net, x, y, page: pageName };
