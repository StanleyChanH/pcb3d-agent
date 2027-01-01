// sch place — place a device by LCSC number via the Source API. Args:
// { lcsc, designator, x, y, rotation?, mirror?, properties? }
const lcsc = String(__A.lcsc || '').trim().toUpperCase();
const designator = String(__A.designator || '').trim();
const x = Number(__A.x), y = Number(__A.y);
if (!/^C\d{3,}$/.test(lcsc)) __fail('BAD_LCSC', `Not an LCSC part number: "${__A.lcsc}"`);
if (!designator) __fail('BAD_DESIGNATOR', 'Missing --designator');
if (!Number.isFinite(x) || !Number.isFinite(y)) __fail('BAD_COORD', 'x/y must be numbers (schematic unit = 10 mil)');
const rotation = Number(__A.rotation ?? 0);
const mirror = Boolean(__A.mirror);

let dev = await eda.lib_Device.getByLcscIds(lcsc).catch((e) => __fail('LOOKUP_FAILED', e.message));
if (!dev) __fail('NOT_FOUND', `No device for ${lcsc}`);
if (Array.isArray(dev)) dev = dev[0];

// duplicate designator guard on this page
try {
  const existing = await eda.sch_SourcePrimitiveComponent.get({ ...__ctx, designator });
  if (existing && existing.ok) __fail('DUPLICATE_DESIGNATOR', `${designator} already exists on ${pageName} (primitiveId ${existing.value.primitiveId})`);
} catch (e) {
  if (/PCB3D:/.test(String(e && e.message))) throw e;
}

const res = await eda.sch_SourcePrimitiveComponent.add({
  ...__ctx, libraryUuid: dev.libraryUuid, name: dev.name, x, y, designator, rotation, mirror,
  ...(__A.properties && typeof __A.properties === 'object' ? { properties: __A.properties } : {}),
});
const value = __must(res, `add ${designator}`);
const primitiveId = value.primitiveId;

// read back pins through the fallback chain
await __sleep(300);
let pins = [];
try { const g = await eda.sch_SourcePin.getGeometry({ ...__ctx, primitiveId }); if (g && g.ok) pins = g.value || []; } catch { pins = []; }
let pinSource = 'getGeometry';
if (!pins.length) {
  const comp = __must(await eda.sch_SourcePrimitiveComponent.get({ ...__ctx, designator }), `get ${designator}`);
  const anchor = { x: comp.x, y: comp.y };
  pins = (comp.pins || []).map((p) => {
    const dx = p.x - anchor.x, dy = p.y - anchor.y;
    const side = Math.abs(dx) >= Math.abs(dy) ? (dx < 0 ? 'left' : 'right') : (dy > 0 ? 'top' : 'bottom');
    return { pinId: p.pinId, pinNumber: p.pinNumber, pinName: p.pinName, x: p.x, y: p.y, side, length: null, direction: null, sideSource: 'derived-from-anchor' };
  });
  pinSource = 'get().pins';
}
return {
  designator, primitiveId, lcsc, device: dev.name, x, y, rotation, mirror,
  partClass: dev.otherProperty && dev.otherProperty['JLCPCB Part Class'],
  footprint: dev.footprintName, pinSource, pins,
  note: 'First placement of a device in a project can leave the footprint binding incomplete; run `sch drc --heal` after placing.',
};
