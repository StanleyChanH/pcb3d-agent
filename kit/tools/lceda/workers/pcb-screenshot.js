// pcb screenshot — PNG of the current PCB canvas as base64. Args: { zoom?: "board"|"all", wait?: ms }
const tabId = await __openPcb();
try {
  if (__A.zoom === 'all') await eda.dmt_EditorControl.zoomToAllPrimitives(tabId);
  else await eda.pcb_Document.zoomToBoardOutline();
} catch { /* zoom helpers are best-effort */ }
// Give the renderer time to paint: background/visible windows need longer than headless ones.
const wait = Number(__A.wait ?? 1200);
await __sleep(wait);
let img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tabId);
if (!img) __fail('NO_IMAGE', 'getCurrentRenderedAreaImage returned nothing');
// A uniformly black capture compresses to a few KB; retry once with a longer settle time.
if (img.size < 6000) {
  await __sleep(2500);
  img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tabId);
}
return { fileName: 'pcb.png', size: img.size, type: img.type, b64: await __b64(img), note: img.size < 6000 ? 'capture looks blank (window not painted?) — reopen with --no-headless and retry' : undefined };
