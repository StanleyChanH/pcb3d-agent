// pcb place — move/rotate/flip a component. Args: { designator, x, y, rotation?, bottom?, lock? }
const designator = String(__A.designator || '').trim();
if (!designator) __fail('BAD_DESIGNATOR', 'Missing --designator');
const x = Number(__A.x), y = Number(__A.y);
if (!Number.isFinite(x) || !Number.isFinite(y)) __fail('BAD_COORD', 'x/y must be numbers (mil)');
const tabId = await __openPcb();
const comps = await eda.pcb_PrimitiveComponent.getAll();
const c = comps.find((k) => k.getState_Designator() === designator);
if (!c) __fail('NOT_FOUND', `Component ${designator} not on PCB`, comps.map((k) => k.getState_Designator()));
const patch = { x, y };
if (__A.rotation !== undefined) patch.rotation = Number(__A.rotation);
if (__A.bottom !== undefined) patch.layer = __A.bottom ? 2 : 1;
if (__A.lock !== undefined) patch.primitiveLock = Boolean(__A.lock);
await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(), patch);
const again = (await eda.pcb_PrimitiveComponent.getAll()).find((k) => k.getState_Designator() === designator);
return {
  designator, primitiveId: again.getState_PrimitiveId(), x: again.getState_X(), y: again.getState_Y(),
  rotation: again.getState_Rotation(), layer: again.getState_Layer(), side: again.getState_Layer() === 2 ? 'bottom' : 'top',
};
