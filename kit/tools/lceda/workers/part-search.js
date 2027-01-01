// part search — FUZZY. Results with supplierId starting "C99" are community pseudo numbers and
// must never go into a BOM. Args: { q, limit }
const q = String(__A.q || '').trim();
if (!q) __fail('BAD_QUERY', 'Missing --q');
const limit = Math.max(1, Math.min(50, Number(__A.limit || 10)));
let res;
try {
  res = await eda.lib_Device.search(q, undefined, undefined, undefined, limit, 1);
} catch (e) {
  if (/DOCUMENT_NOT_READY/.test(String(e && e.message))) {
    await __sleep(2500);
    try { res = await eda.lib_Device.search(q, undefined, undefined, undefined, limit, 1); } catch (e2) { __fail('SEARCH_FAILED', e2.message); }
  } else __fail('SEARCH_FAILED', e && e.message);
}
const rows = (res || []).map((d) => ({
  name: d.name,
  lcsc: d.supplierId || null,
  pseudo: /^C99/.test(String(d.supplierId || '')),
  partClass: d.otherProperty && d.otherProperty['JLCPCB Part Class'],
  manufacturer: d.otherProperty && d.otherProperty['Manufacturer'],
  footprint: d.footprintName || (d.footprint && d.footprint.name),
  description: (d.description || '').slice(0, 160),
}));
return { query: q, count: rows.length, results: rows, note: 'Fuzzy results. Verify any candidate with `part lookup --lcsc` before using it.' };
