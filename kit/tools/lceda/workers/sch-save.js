// sch save — save all schematic pages of this board and wait for disk persist. Args: {}
const pages = board.schematic.page || [];
const saved = [];
for (const pg of pages) {
  try {
    const tabId = await eda.dmt_EditorControl.openDocument(pg.uuid);
    if (!tabId) { saved.push({ page: pg.name, ok: false, reason: 'openDocument returned undefined' }); continue; }
    await eda.dmt_EditorControl.activateDocument(tabId);
    await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
    const r = await eda.sch_Document.save();
    saved.push({ page: pg.name, ok: r !== false, result: __toJson(r) });
  } catch (e) { saved.push({ page: pg.name, ok: false, reason: e.message }); }
}
const persist = await __persist().catch((e) => ({ ok: false, error: e.message }));
return { saved, persist: __toJson(persist) };
