// pcb import — import schematic changes into the PCB (non-interactive). Args: {}
const tabId = await __openPcb();
const ok = await eda.pcb_Document.importChanges();
if (!ok) __fail('IMPORT_FAILED', 'importChanges returned false');
await __sleep(800);
const ids = await eda.pcb_PrimitiveComponent.getAllPrimitiveId();
const comps = await eda.pcb_PrimitiveComponent.get(ids);
return {
  imported: true,
  components: (comps || []).map((c) => ({ designator: c.getState_Designator(), primitiveId: c.getState_PrimitiveId(), x: c.getState_X(), y: c.getState_Y(), layer: c.getState_Layer(), rotation: c.getState_Rotation() })),
  note: 'Imported components land outside the outline. Place them with `pcb place` before routing.',
};
