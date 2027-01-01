// pcb delete — remove primitives by kind + id, all of a kind, or all of a kind on a layer / on a net. Args:
// { kind: "polyline"|"pour"|"line"|"via"|"component"|"pad", id?: string, layer?: number, net?: string }
const tabId = await __openPcb();
const kind = String(__A.kind || '');
const classes = {
  polyline: 'pcb_PrimitivePolyline', pour: 'pcb_PrimitivePour', line: 'pcb_PrimitiveLine',
  via: 'pcb_PrimitiveVia', component: 'pcb_PrimitiveComponent', pad: 'pcb_PrimitivePad',
};
const cls = classes[kind];
if (!cls) __fail('BAD_KIND', `kind must be one of ${Object.keys(classes).join('|')}`);
const api = eda[cls];
if (!api || typeof api.delete !== 'function') __fail('UNSUPPORTED', `${cls}.delete is not available`);
let ids = [];
if (__A.id) ids = [String(__A.id)];
else {
  let all = await api.getAllPrimitiveId();
  ids = Array.isArray(all) ? all : [];
  if (__A.layer !== undefined || __A.net) {
    const objs = (await api.get(ids)) || [];
    const layer = __A.layer !== undefined ? Number(__A.layer) : null;
    const net = __A.net ? String(__A.net) : null;
    ids = objs
      .filter((o) => layer === null || (o.getState_Layer && o.getState_Layer() === layer))
      .filter((o) => net === null || (o.getState_Net && o.getState_Net() === net))
      .map((o) => o.getState_PrimitiveId());
  }
}
if (!ids.length) return { kind, deleted: 0, ids: [], filter: { layer: __A.layer ?? null, net: __A.net ?? null } };
if (ids.length > 500 && !__A.id) __fail('TOO_MANY', `Refusing to delete ${ids.length} primitives without explicit ids`);
const r = await api.delete(ids);
await __sleep(300);
return { kind, deleted: ids.length, ids, filter: { layer: __A.layer ?? null, net: __A.net ?? null }, result: __toJson(r), note: kind === 'line' || kind === 'via' ? 'Run `pcb drc` afterwards; deleted routes show up as "No Connection".' : undefined };
