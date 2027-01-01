// pcb save — save the PCB document. Args: {}
const tabId = await __openPcb();
const r = await eda.pcb_Document.save();
return { saved: r !== false, result: __toJson(r) };
