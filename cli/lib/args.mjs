// Shared argument parsing helpers + typed CLI error for the pcb3d CLI.
// Zero dependencies (Node built-ins only). Node >= 20.

/**
 * Flags that never consume the following token as a value.
 * Everything else that is followed by a non-flag token treats that token as its value.
 */
export const BOOLEAN_FLAGS = new Set([
  'pretty', 'json', 'help', 'h', 'version',
  'here', 'force', 'no-git', 'check', 'prune',
  'passed', 'failed', 'in-progress', 'skipped',
]);

/**
 * Parse an argv array (without the node binary and script path) into
 * { positionals, flags }. Repeated value flags collect into arrays.
 * `--flag=value`, `--flag value` and bare `--flag` (boolean or trailing) are supported.
 */
export function parseArgs(argv) {
  const positionals = [];
  const flags = {};
  const push = (name, value) => {
    if (Object.prototype.hasOwnProperty.call(flags, name)) {
      flags[name] = [].concat(flags[name], value);
    } else {
      flags[name] = value;
    }
  };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--') {
      for (const rest of argv.slice(i + 1)) positionals.push(rest);
      break;
    }
    if (arg.startsWith('--')) {
      let name = arg.slice(2);
      let value;
      const eq = name.indexOf('=');
      if (eq !== -1) {
        value = name.slice(eq + 1);
        name = name.slice(0, eq);
      } else if (BOOLEAN_FLAGS.has(name)) {
        value = true;
      } else if (i + 1 < argv.length && argv[i + 1] !== undefined && !argv[i + 1].startsWith('-')) {
        value = argv[++i];
      } else {
        value = true;
      }
      push(name, value);
    } else if (arg.length > 1 && arg.startsWith('-')) {
      push(arg.slice(1), true);
    } else {
      positionals.push(arg);
    }
  }
  return { positionals, flags };
}

/** Error carrying a machine-readable code + optional hint; rendered as { ok:false, error:{code,message,hint} }. */
export class CliError extends Error {
  constructor(code, message, hint = null) {
    super(message);
    this.name = 'CliError';
    this.code = code;
    this.hint = hint;
  }

  toPayload() {
    const error = { code: this.code, message: this.message };
    if (this.hint) error.hint = this.hint;
    return { ok: false, error };
  }
}

export function hasFlag(flags, name) {
  return Object.prototype.hasOwnProperty.call(flags, name);
}

/** Single (last) string value of a flag, or `fallback` when absent / given without a value. */
export function flagVal(flags, name, fallback = null) {
  if (!hasFlag(flags, name)) return fallback;
  const v = flags[name];
  if (v === true) return fallback;
  if (Array.isArray(v)) return v.length ? String(v[v.length - 1]) : fallback;
  return String(v);
}

/** All values of a repeatable flag (`--evidence a --evidence b`) as a string array. */
export function flagList(flags, name) {
  if (!hasFlag(flags, name)) return [];
  const v = flags[name];
  const arr = Array.isArray(v) ? v : [v];
  return arr.map((x) => (x === true ? '' : String(x))).filter((x) => x !== '');
}
