// export — fabrication outputs written straight to disk via the editor's filesystem API
// (CLI-opened sessions are not restricted by the GUI path whitelist). The Node side creates the
// target directories and passes absolute forward-slash paths.
// Args: { what: ["gerber","bom","cpl","step","pdf"], fabDir, exportsDir, name, bomTsv?, cplTsv? }
const tabId = await __openPcb();
const name = String(__A.name || 'board');
const fabDir = String(__A.fabDir || __A.outDir).replace(/\\/g, '/').replace(/\/$/, '');
const exportsDir = String(__A.exportsDir || fabDir).replace(/\\/g, '/').replace(/\/$/, '');
const files = [];
const save = async (kind, file, dir, fileName, extra) => {
  if (!file) { files.push({ kind, ok: false, reason: 'export returned undefined' }); return; }
  const p = `${dir}/${fileName}`;
  const ok = await eda.sys_FileSystem.saveFileToFileSystem(p, file);
  files.push({ kind, ok: Boolean(ok), path: p, bytes: file.size, mime: file.type, ...(extra || {}) });
};
for (const k of Array.isArray(__A.what) ? __A.what : [__A.what]) {
  switch (k) {
    case 'gerber':
      await save('gerber', await eda.pcb_ManufactureData.getGerberFile(`${name}_Gerber`), fabDir, `${name}_Gerber.zip`, { note: 'Defaults = editor one-click export (mm, 4:5, JLC object set). Drill file may carry a .txt extension.' });
      break;
    case 'bom':
      await save('bom', await eda.pcb_ManufactureData.getBomFile(`${name}_BOM`, 'xlsx'), fabDir, `${name}_BOM.xlsx`);
      if (__A.bomTsv) await save('bom_tsv', await eda.pcb_ManufactureData.getBomFile(`${name}_BOM`, 'csv'), fabDir, `${name}_BOM.tsv`, { note: 'UTF-16LE tab-separated with BOM despite the "csv" export type' });
      break;
    case 'cpl':
      await save('cpl', await eda.pcb_ManufactureData.getPickAndPlaceFile(`${name}_CPL`, 'xlsx', 'mm'), fabDir, `${name}_CPL.xlsx`);
      if (__A.cplTsv) await save('cpl_tsv', await eda.pcb_ManufactureData.getPickAndPlaceFile(`${name}_CPL`, 'csv', 'mm'), fabDir, `${name}_CPL.tsv`, { note: 'UTF-16LE tab-separated with BOM despite the "csv" export type' });
      break;
    case 'step':
      await save('step', await eda.pcb_ManufactureData.get3DFile(`${name}`, 'step', ['Component Model', 'Via', 'Silkscreen', 'Wire In Signal Layer'], 'Outfit', true), exportsDir, `${name}.step`, { note: 'Only STEP-bound or auto-generated component models appear (autoGenerateModels=true).' });
      break;
    case 'pdf':
      await save('pdf', await eda.pcb_ManufactureData.getPdfFile(`${name}`), exportsDir, `${name}.pdf`);
      break;
    default:
      __fail('BAD_WHAT', `Unknown export kind "${k}"`, ['gerber', 'bom', 'cpl', 'step', 'pdf']);
  }
}
return { files };
