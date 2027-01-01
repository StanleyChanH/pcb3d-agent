#!/usr/bin/env node
// pcb3d — zero-dependency CLI for the pcb3d-agent hardware design kit (Node >= 20).
// Every command prints one JSON object on stdout; exit code 0 = ok, 1 = failure.
// `--pretty` pretty-prints the JSON.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs, CliError, hasFlag } from './lib/args.mjs';
import { cmdDoctor } from './commands/doctor.mjs';
import { cmdInit } from './commands/init.mjs';
import { cmdSync } from './commands/sync.mjs';
import { cmdStatus } from './commands/status.mjs';
import { cmdGate } from './commands/gate.mjs';
import { cmdVerify } from './commands/verify.mjs';

export const VERSION = (() => {
  try {
    const pkg = JSON.parse(
      fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), 'package.json'), 'utf8'),
    );
    return typeof pkg.version === 'string' ? pkg.version : '0.0.0';
  } catch {
    return '0.0.0';
  }
})();

const USAGE = `pcb3d ${VERSION} — hardware design agent kit CLI (docs/CONTRACTS.md is the source of truth)

Usage: pcb3d <command> [options]

Commands:
  doctor                                    Detect node, LCEDA/EasyEDA Pro, uv, python, openscad,
                                            git and agent CLIs/configs; check if this is a pcb3d project.
                                            Does NOT start the editor.
  init [dir] [--here] [--name N]            Scaffold the project layout (CONTRACTS §2):
      [--agents id1,id2|all]                skills, kit, templates, MCP configs, state, manifest.
      [--force] [--no-git] [--kit-root <p>]
  sync [--kit-root <p>] [--check] [--prune] Re-copy kit/ + skills/ using the manifest; --check only
                                            reports (exit 1 on drift); removed files listed, not
                                            deleted, unless --prune.
  status                                    Stage table with evidence_ok checks + next actionable stage.
  gate <stage> --passed|--failed|           Update .pcb3d/state.json; refuses out-of-order stages,
      --in-progress|--skipped               missing evidence, and skips without a reason.
      [--reason TEXT] [--evidence path]…
  verify [--project .] [--python <exe>]     Run the Python verify suite via uv and update fab-verify
                                            from the report's ok.

Global options:
  --pretty          Pretty-print JSON output
  --help, -h        Show this help
  --version         Print the CLI version

All output is JSON on stdout; exit code 0 = ok, 1 = failure.
Kit root resolution: --kit-root > $PCB3D_KIT_ROOT > parent of cli/ > <cwd>/.pcb3d/kit.
`;

const COMMANDS = {
  doctor: cmdDoctor,
  init: cmdInit,
  sync: cmdSync,
  status: cmdStatus,
  gate: cmdGate,
  verify: cmdVerify,
};

export async function main(argv) {
  const { positionals, flags } = parseArgs(argv);
  const pretty = hasFlag(flags, 'pretty');
  const emit = (payload, code) => {
    process.stdout.write(JSON.stringify(payload, null, pretty ? 2 : undefined) + '\n');
    process.exitCode = code;
  };

  if (hasFlag(flags, 'help') || hasFlag(flags, 'h')) {
    process.stdout.write(USAGE);
    process.exitCode = 0;
    return;
  }
  if (hasFlag(flags, 'version')) {
    emit({ ok: true, name: 'pcb3d', version: VERSION }, 0);
    return;
  }

  const name = positionals.shift();
  if (!name) {
    process.stdout.write(USAGE);
    process.exitCode = 1;
    return;
  }
  const cmd = COMMANDS[name];
  if (!cmd) {
    emit(
      {
        ok: false,
        error: { code: 'UNKNOWN_COMMAND', message: `unknown command "${name}"`, hint: 'run "pcb3d --help"' },
      },
      1,
    );
    return;
  }

  try {
    const result = await cmd({ positionals, flags, pretty, cwd: process.cwd() });
    emit(result ?? { ok: true }, result && result.ok === false ? 1 : 0);
  } catch (err) {
    if (err instanceof CliError) emit(err.toPayload(), 1);
    else {
      emit(
        {
          ok: false,
          error: {
            code: 'INTERNAL',
            message: err?.message ?? String(err),
            stack: err?.stack ? err.stack.split('\n').slice(0, 6).join('\n') : null,
          },
        },
        1,
      );
    }
  }
}

function isMain() {
  try {
    if (!process.argv[1]) return false;
    const self = pathToFileURL(fs.realpathSync(fileURLToPath(import.meta.url))).href;
    const entry = pathToFileURL(fs.realpathSync(process.argv[1])).href;
    return self === entry || self.toLowerCase() === entry.toLowerCase();
  } catch {
    return false;
  }
}

if (isMain()) main(process.argv.slice(2));
