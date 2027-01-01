// sch netflag — power/ground flag. Args: { type: "power"|"ground", net, x, y, rotation? }
// rotation 0: power points up (pin at anchor, below the symbol); ground points down (pin at anchor).
const type = String(__A.type || 'power').toLowerCase();
const net = String(__A.net || '').trim();
const x = Number(__A.x), y = Number(__A.y);
if (!['power', 'ground', 'analog_ground', 'protect_ground'].includes(type)) __fail('BAD_TYPE', 'type must be power|ground|analog_ground|protect_ground');
if (!net) __fail('BAD_NET', 'Missing --net');
if (!Number.isFinite(x) || !Number.isFinite(y)) __fail('BAD_COORD', 'x/y must be numbers');
const map = { power: 'Power', ground: 'Ground', analog_ground: 'AnalogGround', protect_ground: 'ProtectGround' };
const rotation = Number(__A.rotation ?? 0);
const value = __must(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...__ctx, type: map[type], net, x, y, rotation, mirror: Boolean(__A.mirror) }), 'addNetFlag');
const primitiveId = value.primitiveId !== undefined ? value.primitiveId : value;
return { primitiveId, type, net, x, y, rotation, page: pageName };
