// pcb rules — read or edit the current PCB design-rule configuration. Args:
//   { op: "get"|"set", path?: "Physics.Via Size.viaSize.form", set?: { key: number|boolean|string } }
// Units inside the configuration are mm unless the node carries its own "unit" field.
const tabId = await __openPcb();
const cur = await eda.pcb_Drc.getCurrentRuleConfiguration();
if (!cur || !cur.config) __fail('EDA_ERROR', 'getCurrentRuleConfiguration returned nothing');
const path = String(__A.path || '').split('.').map((s) => s.trim()).filter(Boolean);
function resolve(cfg, create) {
  let node = cfg;
  const walked = [];
  for (const k of path) {
    if (node != null && typeof node === 'object' && k in node) {
      node = node[k];
      walked.push(k);
    } else if (create) {
      node[k] = {};
      node = node[k];
      walked.push(k);
    } else {
      __fail('NOT_FOUND', `rule path "${path.join('.')}" not found at "${k}"`, { walked, available: node && typeof node === 'object' ? Object.keys(node) : [] });
    }
  }
  return node;
}
if (__A.op === 'get' || __A.op === undefined) {
  const node = resolve(cur.config, false);
  return { op: 'get', name: cur.name, path: path.length ? path.join('.') : null, value: __toJson(node) };
}
if (__A.op !== 'set') __fail('BAD_ARGS', 'op must be get|set');
const sets = __A.set && typeof __A.set === 'object' ? __A.set : {};
if (!Object.keys(sets).length) __fail('BAD_ARGS', 'set needs at least one --set key=value');
const node = resolve(cur.config, false);
if (!node || typeof node !== 'object' || Array.isArray(node)) __fail('BAD_ARGS', `rule path "${path.join('.')}" is not an editable object`);
const before = {};
for (const [k, v] of Object.entries(sets)) {
  if (!(k in node)) __fail('NOT_FOUND', `key "${k}" not in ${path.join('.')}`, { available: Object.keys(node) });
  before[k] = node[k];
  node[k] = v;
}
const ok = await eda.pcb_Drc.overwriteCurrentRuleConfiguration(cur.config);
if (!ok) __fail('EDA_ERROR', 'overwriteCurrentRuleConfiguration returned false');
const after = await eda.pcb_Drc.getCurrentRuleConfiguration();
return { op: 'set', name: after && after.name, path: path.join('.'), before, set: sets, value: __toJson(resolve(after.config, false)), note: 'Rules apply to new primitives and to DRC; existing tracks/vias keep their sizes (use `pcb via resize`).' };
