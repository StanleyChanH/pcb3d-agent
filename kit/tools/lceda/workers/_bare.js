// Bare helpers — available in every worker (async function body). No project context here.
const __A = __CLI__.args || {};
const __fail = (code, msg, extra) => {
  const e = new Error(`PCB3D:${code}: ${msg}`);
  if (extra !== undefined) e.message += ' ' + JSON.stringify(extra).slice(0, 800);
  throw e;
};
const __must = (res, what) => {
  if (res === undefined || res === null || res.ok === false) {
    __fail('EDA_ERROR', `${what} failed`, res && res.error ? res.error : res);
  }
  return res.value !== undefined ? res.value : res;
};
const __sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const __toJson = (v) => {
  try {
    return JSON.parse(JSON.stringify(v));
  } catch {
    return String(v);
  }
};
// Convert a File/Blob to base64 (for small payloads returned through JSON).
async function __b64(file) {
  const buf = await file.arrayBuffer();
  let bin = '';
  const bytes = new Uint8Array(buf);
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}
