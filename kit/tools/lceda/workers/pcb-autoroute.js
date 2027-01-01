// pcb autoroute — classic engine, blocking (hard cap 900 s inside the API). Args: { nets?: [], ignore?: [], timeoutNote? }
const tabId = await __openPcb();
const props = {};
if (Array.isArray(__A.nets) && __A.nets.length) props.RoutingNets = __A.nets;
if (Array.isArray(__A.ignore) && __A.ignore.length) props.ignoreNets = __A.ignore;
const t0 = Date.now();
const r = await eda.pcb_Document.autoRouting(Object.keys(props).length ? props : undefined);
const ids = await eda.pcb_PrimitiveLine.getAllPrimitiveId();
return {
  success: Boolean(r && r.success), routedNets: r && r.successNetsCount, totalNets: r && r.totalNetsCount,
  failedNets: r && r.failedNets, durationMs: (r && r.duration) || Date.now() - t0, trackSegments: ids.length,
  note: 'Autorouter output must be reviewed (widths, return paths, silkscreen). Route power/critical nets manually if needed.',
};
