// sch pins — pin geometry with fallback chain. Args: { designator }
const designator = String(__A.designator || '').trim();
if (!designator) __fail('BAD_DESIGNATOR', 'Missing --designator');
const comp = await eda.sch_SourcePrimitiveComponent.get({ ...__ctx, designator });
if (!comp || comp.ok === false) __fail('NOT_FOUND', `Component ${designator} not found on ${pageName}`, comp && comp.error);
const c = comp.value;
let pins = [];
let pinSource = 'getGeometry';
try {
  const g = await eda.sch_SourcePin.getGeometry({ ...__ctx, primitiveId: c.primitiveId });
  if (g && g.ok) pins = g.value || [];
} catch { pins = []; }
if (!pins.length) {
  pinSource = 'get().pins';
  pins = (c.pins || []).map((p) => {
    const dx = p.x - c.x, dy = p.y - c.y;
    const side = Math.abs(dx) >= Math.abs(dy) ? (dx < 0 ? 'left' : 'right') : (dy > 0 ? 'top' : 'bottom');
    return { pinId: p.pinId, pinNumber: p.pinNumber, pinName: p.pinName, x: p.x, y: p.y, side, length: null, direction: null, sideSource: 'derived-from-anchor' };
  });
}
const p = c.properties || {};
return {
  designator, primitiveId: c.primitiveId, x: c.x, y: c.y, rotation: c.rotation, mirror: c.mirror, page: pageName,
  lcsc: p['Supplier Part'], partClass: p['JLCPCB Part Class'], device: p.Device, footprint: p.Footprint, model3d: p['3D Model Title'],
  pinSource, pins,
};
