// Project / board context — appended after _bare.js for workers that operate on the open project.
// Exposes: projectId, board, schematicUuid, schematicName, pageName, pageUuid, pcbUuid, __ctx,
//          __openPage(), __openPcb(), __persist(). Ids are resolved per call and never persisted.
const __cur = await eda.dmt_Project.getCurrentProjectInfo();
if (!__cur || !__cur.uuid) __fail('NO_PROJECT', 'No project is open in this session. Run `open` or `project create` first.');
const projectId = __cur.uuid;
const __boards = await eda.dmt_Board.getAllBoardsInfo();
if (!__boards.length) __fail('NO_BOARD', 'Project has no board. Wait for the default board or create one.');
const board = __A.board ? __boards.find((b) => b.name === __A.board) : __boards[0];
if (!board) __fail('BOARD_NOT_FOUND', `Board "${__A.board}" not found`, __boards.map((b) => b.name));
const schematicUuid = board.schematic && board.schematic.uuid;
const schematicName = board.schematic && board.schematic.name;
const __pages = (board.schematic && board.schematic.page) || [];
if (!__pages.length) __fail('NO_PAGE', 'Board schematic has no page');
const pageName = __A.page ? (__pages.find((p) => p.name === __A.page) || {}).name : __pages[0].name;
if (!pageName) __fail('PAGE_NOT_FOUND', `Page "${__A.page}" not found`, __pages.map((p) => p.name));
const pageUuid = (__pages.find((p) => p.name === pageName) || {}).uuid;
const pcbUuid = board.pcb && board.pcb.uuid;
const __ctx = { projectId, schematicName, pageName };

async function __activate(docUuid, label) {
  const tabId = await eda.dmt_EditorControl.openDocument(docUuid);
  if (!tabId) __fail('OPEN_FAILED', `openDocument(${label}) returned undefined`);
  await eda.dmt_EditorControl.activateDocument(tabId);
  const ready = await eda.dmt_EditorControl.waitForDocumentReady(tabId, 30000);
  if (!ready) __fail('NOT_READY', `${label} document not ready within 30 s`);
  return tabId;
}
async function __openPage() {
  const tabId = await __activate(pageUuid, 'schematic page');
  const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
  return { tabId, consistent };
}
async function __openPcb() {
  if (!pcbUuid) __fail('NO_PCB', 'Board has no PCB');
  return __activate(pcbUuid, 'PCB');
}
async function __persist(timeoutMs = 60000) {
  try {
    const r = await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs });
    if (r && r.ok === false) __fail('PERSIST_FAILED', 'waitForPersistReady failed', r.error);
    return r && r.value ? r.value : r;
  } catch (e) {
    if (/PERSIST_TIMEOUT/.test(String(e && e.message))) {
      await __sleep(1500);
      return eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 120000 });
    }
    throw e;
  }
}
