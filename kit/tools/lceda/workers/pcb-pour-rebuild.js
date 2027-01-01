// pcb pour rebuild — rebuild all copper regions and wait. Args: {}
const tabId = await __openPcb();
const t0 = Date.now();
const poured = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
await __sleep(1500);
const poured2 = (await eda.pcb_PrimitivePour.rebuildAllCopperRegions()) || poured;
const list = Array.isArray(poured2) ? poured2 : [];
return { rebuilt: true, pouredRegions: list.length, durationMs: Date.now() - t0, note: list.length ? 'fill present' : 'no fill produced' };
