# Writing a worker (`run --file`)

A worker is the body of an `async function` executed inside the editor's extension runtime. It has
the global `eda` object (the extension API), `__CLI__` (the CLI context), and — with the default
prelude — the helpers below. Use a worker only when no built-in command does what you need; prefer
adding a built-in worker to the kit over one-off scripts.

## Procedure

1. **Discover the API.** `node .pcb3d/kit/tools/lceda/lceda.mjs api --class pcb_PrimitiveLine --method create`
   → read the signature and return shape. Never trust memory for an API you have not called in this
   client version.
2. **Write the worker** (template below). Check every API result with `__must()` or inspect
   `res.ok === false` yourself — `ok:true` from the CLI only means the code ran.
3. **Dry-run read-only.** Comment out the mutation and run the worker so it only reads and returns
   what it would change (ids, coordinates). There is no JS validator for workers.
4. **Run.** `lceda.mjs run --file my.js --args '{"designator":"R1"}' --prelude project --timeout 60000`.
5. **Persist.** If you mutated the schematic call `__persist()`; if you mutated the PCB call
   `eda.pcb_Document.save()`. Then run the matching DRC command and store evidence.

## Template

```js
// my-worker.js — args: { designator }
const designator = String(__A.designator || '').trim();
if (!designator) __fail('BAD_DESIGNATOR', 'Missing args.designator');
const tabId = await __openPage();                 // open + activate + wait ready + wait consistent
const comp = __must(await eda.sch_SourcePrimitiveComponent.get({ ...__ctx, designator }), 'component get');
// ... do work; return plain JSON only (no class instances, no File objects — use __b64 / __toJson)
return { designator, tabId, result: __toJson(comp) };
```

## Helpers

| Helper | Prelude | Purpose |
|---|---|---|
| `__A` | bare | `__CLI__.args` — the object passed with `--args` |
| `__fail(code, msg, extra?)` | bare | throw a typed error → `error.code` in the envelope (classify on it) |
| `__must(res, what)` | bare | unwrap `{ ok, value }` or fail with `EDA_ERROR` |
| `__sleep(ms)` | bare | wait |
| `__toJson(v)` | bare | strip proxies/class instances for the return value |
| `await __b64(file)` | bare | File/Blob → base64 string (small payloads) |
| `projectId`, `board`, `schematicUuid`, `pageName`, `pageUuid`, `pcbUuid` | project | resolved per call, never persisted |
| `__ctx` | project | `{ projectId, schematicName, pageName }` — spread into `sch_*` calls |
| `await __openPage()` | project | `openDocument` → `activateDocument` → `waitForDocumentReady` (30 s) → `waitForAllDocsConsistent` (60 s) |
| `await __openPcb()` | project | same for the PCB document |
| `await __persist()` | project | `sch_SourceDocument.waitForPersistReady` (retries once on `PERSIST_TIMEOUT`) |

`--prelude bare` = helpers only (no project needed). `--prelude none` = your file is sent as-is.

## Return values and limits

* Return JSON-serialisable data. The envelope carries it as `value`; `durationMs` and `logs` are added.
* Large payloads (STEP, screenshots) go through `__b64` and are written to disk by the Node side — for
  new built-ins, return `{ b64 }` and add the file write in `lceda.mjs` (see `cmdPcb` → `screenshot`).
* The default timeout is 60 s; `REQUEST_TIMEOUT` maps to `TIMEOUT` and the code **keeps running inside
  the editor** — always check state (`pcb components`, DRC) before retrying.

## Adding a built-in worker to the kit

1. `kit/tools/lceda/workers/<name>.js` (uses the helpers; first line documents the args).
2. A `case` in `kit/tools/lceda/lceda.mjs` that parses CLI flags, converts units and calls `runWorker`.
3. The row in `docs/CONTRACTS.md` §3 and `skills/lceda-cli/references/commands.md`.
4. A real-client check: run it on `examples/blink` and record the result in `references/pitfalls.md`
   if anything surprising showed up.
