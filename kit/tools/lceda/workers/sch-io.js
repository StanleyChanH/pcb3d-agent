// sch io — export netlist (Protel2) or BOM as base64. Args: { kind: "netlist"|"bom", name?, bomType?: "xlsx"|"csv", netlistType? }
const kind = String(__A.kind || '');
const name = String(__A.name || (kind === 'bom' ? 'BOM' : 'Netlist'));
await __openPage();
let file;
if (kind === 'netlist') {
  file = await eda.sch_ManufactureData.getNetlistFile(name, __A.netlistType || 'Protel2');
} else if (kind === 'bom') {
  file = await eda.sch_ManufactureData.getBomFile(name, __A.bomType === 'csv' ? 'csv' : 'xlsx');
} else __fail('BAD_KIND', 'kind must be netlist or bom');
if (!file) __fail('EXPORT_FAILED', `${kind} export returned undefined`);
let text = null;
if (kind === 'netlist') { try { text = await file.text(); } catch { text = null; } }
return { kind, fileName: file.name || name, size: file.size, type: file.type, b64: await __b64(file), ...(text ? { text } : {}) };
