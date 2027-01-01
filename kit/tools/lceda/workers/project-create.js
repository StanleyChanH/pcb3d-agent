// project create — runs in a BARE session (no project open). Args: { name }
// Validated behaviour (LCEDA Pro 4.1.148): createProject initialises no documents; the client
// adds a default Board1 (Schematic1/P1 + PCB1) asynchronously ~1-2 s later. Poll for it.
const name = String(__A.name || '').trim();
if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/.test(name)) __fail('BAD_NAME', 'Project name must be ASCII letters/digits/-/_ (max 64)');
const projectUuid = await eda.dmt_Project.createProject(name, name, undefined, undefined, __A.description || `pcb3d-agent project ${name}`);
if (!projectUuid) __fail('CREATE_FAILED', 'createProject returned undefined');
// Validated on 4.1.148: calling openProject() right after the session opens throws a misleading
// "尚未登录，请登录后再试" (not logged in) while the workspace is still initialising. Retry.
let openedOk = false, lastErr = null;
for (let attempt = 0; attempt < 20 && !openedOk; attempt++) {
  try { openedOk = Boolean(await eda.dmt_Project.openProject(projectUuid)); }
  catch (e) { lastErr = e; }
  if (!openedOk) await __sleep(1000);
}
if (!openedOk) __fail('OPEN_FAILED', lastErr ? lastErr.message : 'openProject returned false after 20 attempts');
if (!(await eda.dmt_Project.waitForReady(projectUuid, 60000))) __fail('TREE_NOT_READY', 'project tree not ready');

let boards = [];
const deadline = Date.now() + 30000;
while (Date.now() < deadline) {
  boards = await eda.dmt_Board.getAllBoardsInfo();
  if (boards.some((b) => b.schematic && b.schematic.page && b.schematic.page.length && b.pcb)) break;
  await __sleep(500);
}
if (!boards.length) __fail('NO_DEFAULT_BOARD', 'No default board appeared within 30 s; create one with createBoard()');

// save everything so the .eprj3 on disk is complete before relocation
const b0 = boards[0];
try {
  const tab = await eda.dmt_EditorControl.openDocument(b0.schematic.page[0].uuid);
  if (tab) {
    await eda.dmt_EditorControl.activateDocument(tab);
    await eda.dmt_EditorControl.waitForDocumentReady(tab, 30000);
    await eda.sch_Document.save();
  }
} catch (e) { /* non-fatal */ }
try { await eda.sch_SourceDocument.waitForPersistReady({ projectId: projectUuid, timeoutMs: 30000 }); } catch (e) { /* non-fatal */ }
try {
  const tab = await eda.dmt_EditorControl.openDocument(b0.pcb.uuid);
  if (tab) {
    await eda.dmt_EditorControl.activateDocument(tab);
    await eda.dmt_EditorControl.waitForDocumentReady(tab, 30000);
    await eda.pcb_Document.save();
  }
} catch (e) { /* non-fatal */ }

let projectsPaths = null;
try { projectsPaths = await eda.sys_FileSystem.getProjectsPaths(); } catch (e) { projectsPaths = null; }
return {
  projectUuid,
  boards: boards.map((b) => ({ name: b.name, schematic: b.schematic && b.schematic.name, pages: b.schematic ? b.schematic.page.map((p) => p.name) : [], pcb: b.pcb && b.pcb.name })),
  projectsPaths: Array.isArray(projectsPaths) ? projectsPaths : null,
};
