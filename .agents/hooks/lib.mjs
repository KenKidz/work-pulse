import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

/**
 * Read and parse JSON from stdin (fd 0). Returns `{}` on empty or invalid input.
 * @returns {Record<string, any>}
 */
export function readStdinJson() {
  try {
    const raw = fs.readFileSync(0, 'utf8').trim();
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

/**
 * Emit a single JSON line to stdout.
 * @param {unknown} obj
 */
export function writeJson(obj) {
  process.stdout.write(`${JSON.stringify(obj)}\n`);
}

/**
 * Resolve the repository root from the hook payload, falling back to `.agents/hooks/../..`.
 * @param {Record<string, any>} payload
 * @returns {string}
 */
export function resolveRepoRoot(payload) {
  const candidate =
    (Array.isArray(payload?.workspacePaths) && payload.workspacePaths[0]) ||
    payload?.cwd;
  if (typeof candidate === 'string' && candidate.trim()) {
    return path.resolve(candidate.trim());
  }
  return path.resolve(import.meta.dirname, '..', '..');
}

/**
 * Convert an absolute or repo-relative path into a POSIX repo-relative path.
 * Returns `null` if empty or outside `repoRoot`.
 * @param {string | null | undefined} filePath
 * @param {string} repoRoot
 * @returns {string | null}
 */
export function toRepoRelativePosix(filePath, repoRoot) {
  if (typeof filePath !== 'string' || !filePath.trim()) return null;
  const resolvedRoot = path.resolve(repoRoot);
  const resolvedTarget = path.resolve(resolvedRoot, filePath.trim());
  const rel = path.relative(resolvedRoot, resolvedTarget);
  if (!rel || rel.startsWith('..') || path.isAbsolute(rel)) {
    return null;
  }
  return rel.split(path.sep).join('/');
}

/**
 * Extract a file path argument from Antigravity/MCP tool call args.
 * @param {Record<string, any> | undefined} args
 * @returns {string | null}
 */
export function extractFilePath(args) {
  if (!args || typeof args !== 'object') return null;
  const candidates = [
    args.Path,
    args.path,
    args.TargetFile,
    args.AbsolutePath,
    args.file_path,
    args.FilePath,
  ];
  for (const val of candidates) {
    if (typeof val === 'string' && val.trim()) {
      return val.trim();
    }
  }
  return null;
}

/**
 * Extract a shell command line from tool call args.
 * @param {Record<string, any> | undefined} args
 * @returns {string | null}
 */
export function extractCommandLine(args) {
  if (!args || typeof args !== 'object') return null;
  const candidates = [args.CommandLine, args.command, args.cmd];
  for (const val of candidates) {
    if (typeof val === 'string' && val.trim()) {
      return val.trim();
    }
  }
  return null;
}

/**
 * Return true if `relPath` is a secret env file (`.env`, `.env.*`, `ops/deploy/values.env`),
 * excluding `.example`, `.sample`, and `.template` variants.
 * @param {string | null} relPath
 * @returns {boolean}
 */
export function isEnvSecretPath(relPath) {
  if (!relPath) return false;
  const normalized = relPath.toLowerCase();
  if (normalized === 'ops/deploy/values.env') return true;
  const base = path.posix.basename(normalized);
  if (base === '.env') return true;
  if (base.startsWith('.env.')) {
    if (
      base.endsWith('.example') ||
      base.endsWith('.sample') ||
      base.endsWith('.template')
    ) {
      return false;
    }
    return true;
  }
  return false;
}

const GENERATED_PATHS = new Set([
  'packages/api-client/src/index.ts',
  'packages/api-client/src/index.schemas.ts',
  'contracts/openapi/openapi.json',
]);

/**
 * Return true if `relPath` is an auto-generated API client or OpenAPI contract.
 * @param {string | null} relPath
 * @returns {boolean}
 */
export function isGeneratedPath(relPath) {
  if (!relPath) return false;
  return GENERATED_PATHS.has(relPath);
}

/**
 * Return true if `relPath` is an Alembic migration revision file (excluding `__init__.py`).
 * @param {string | null} relPath
 * @returns {boolean}
 */
export function isAlembicRevisionPath(relPath) {
  if (!relPath) return false;
  if (!/^apps\/api\/alembic\/versions\/[^/]+\.py$/.test(relPath)) return false;
  return path.posix.basename(relPath) !== '__init__.py';
}

/**
 * Return true if `relPath` is tracked by git.
 * @param {string} relPath
 * @param {string} repoRoot
 * @returns {boolean}
 */
export function isGitTracked(relPath, repoRoot) {
  try {
    const res = spawnSync(
      'git',
      ['ls-files', '--error-unmatch', '--', relPath],
      {
        cwd: repoRoot,
        encoding: 'utf8',
        timeout: 3000,
        windowsHide: true,
      },
    );
    return res.status === 0;
  } catch {
    return false;
  }
}

/**
 * Convert a Windows path (`E:\foo\bar`) to a WSL path (`/mnt/e/foo/bar`).
 * @param {string} winPath
 * @returns {string}
 */
export function toWslPath(winPath) {
  const normalized = path.resolve(winPath).replace(/\\/g, '/');
  const match = /^([A-Za-z]):\/(.*)$/.exec(normalized);
  if (!match) return normalized;
  return `/mnt/${match[1].toLowerCase()}/${match[2]}`;
}

/**
 * Truncate command output cleanly to `maxChars`.
 * @param {string} text
 * @param {number} [maxChars=2500]
 * @returns {string}
 */
export function truncateOutput(text, maxChars = 2500) {
  const trimmed = (text || '').trim();
  if (trimmed.length <= maxChars) return trimmed;
  return `${trimmed.slice(0, maxChars)}\n... (truncated)`;
}

/**
 * Run Ruff lint check (`ruff check --no-fix`) on repo-relative Python files.
 * Fails open (`{ ran: false, failed: false, output: '' }`) if Ruff/WSL is unavailable or times out.
 * @param {string[]} relPaths
 * @param {string} repoRoot
 * @param {number} [timeoutMs=10000]
 * @returns {{ ran: boolean, failed: boolean, output: string }}
 */
export function runRuffCheck(relPaths, repoRoot, timeoutMs = 10000) {
  if (!Array.isArray(relPaths) || relPaths.length === 0) {
    return { ran: false, failed: false, output: '' };
  }

  const apiDir = path.join(repoRoot, 'apps', 'api');
  const venvRuff = path.join(apiDir, '.venv', 'bin', 'ruff');
  const absPaths = relPaths.map((p) => path.join(repoRoot, p));

  if (process.platform !== 'win32') {
    const ruffBin = fs.existsSync(venvRuff) ? venvRuff : 'ruff';
    const res = spawnSync(ruffBin, ['check', '--no-fix', ...absPaths], {
      cwd: apiDir,
      encoding: 'utf8',
      timeout: timeoutMs,
      windowsHide: true,
    });
    if (res.error || res.status === null) {
      return { ran: false, failed: false, output: '' };
    }
    const combined = `${res.stdout || ''}\n${res.stderr || ''}`.trim();
    return {
      ran: true,
      failed: res.status === 1,
      output: truncateOutput(combined),
    };
  }

  // Windows: try native ruff on PATH first, then fall back to WSL venv ruff.
  const nativeRes = spawnSync('ruff', ['check', '--no-fix', ...absPaths], {
    cwd: apiDir,
    encoding: 'utf8',
    timeout: timeoutMs,
    windowsHide: true,
  });
  if (!nativeRes.error && nativeRes.status !== null) {
    const combined =
      `${nativeRes.stdout || ''}\n${nativeRes.stderr || ''}`.trim();
    return {
      ran: true,
      failed: nativeRes.status === 1,
      output: truncateOutput(combined),
    };
  }

  if (fs.existsSync(venvRuff)) {
    const pyproject = path.join(apiDir, 'pyproject.toml');
    const wslArgs = [
      '-e',
      toWslPath(venvRuff),
      'check',
      '--no-fix',
      '--config',
      toWslPath(pyproject),
      ...absPaths.map(toWslPath),
    ];
    const wslRes = spawnSync('wsl.exe', wslArgs, {
      cwd: apiDir,
      encoding: 'utf8',
      timeout: timeoutMs,
      windowsHide: true,
      shell: false,
    });
    if (!wslRes.error && wslRes.status !== null && (wslRes.status === 0 || wslRes.status === 1)) {
      const combined = `${wslRes.stdout || ''}\n${wslRes.stderr || ''}`
        .replace(/\0/g, '')
        .trim();
      if (/Wsl\/|E_ACCESSDENIED/i.test(combined)) {
        return { ran: false, failed: false, output: '' };
      }
      return {
        ran: true,
        failed: wslRes.status === 1,
        output: truncateOutput(combined),
      };
    }
  }

  return { ran: false, failed: false, output: '' };
}

/**
 * Wrap a string in POSIX single quotes for safe bash argument passing.
 * @param {string} str
 * @returns {string}
 */
export function shellSingleQuote(str) {
  return `'${String(str).replace(/'/g, "'\\''")}'`;
}

/**
 * Return true if `apps/web/node_modules` is readable natively on the current OS.
 * On Windows, WSL-created pnpm symlinks make `next/package.json` unreadable to Windows Node.
 * @param {string} repoRoot
 * @returns {boolean}
 */
export function isWebNodeModulesReadableNatively(repoRoot) {
  return fs.existsSync(
    path.join(repoRoot, 'apps', 'web', 'node_modules', 'next', 'package.json'),
  );
}

/**
 * Run a Node-based CLI tool under `apps/web` inside WSL.
 * Fails open (`{ ran: false, status: null, output: '' }`) if WSL or Node is unavailable.
 * @param {string} wslWorkDir
 * @param {string} toolRelCmd
 * @param {string[]} args
 * @param {number} timeoutMs
 * @returns {{ ran: boolean, status: number | null, output: string }}
 */
function runWslNodeTool(wslWorkDir, toolRelCmd, args, timeoutMs) {
  const quotedArgs = args.map(shellSingleQuote).join(' ');
  const bashCmd = [
    'if ! command -v node >/dev/null 2>&1; then',
    '  for d in "$HOME"/.nvm/versions/node/*/bin "$HOME/.volta/bin" "$HOME/.fnm/current/bin" "$HOME/.local/share/pnpm" "$HOME/.local/bin"; do',
    '    [ -d "$d" ] && PATH="$d:$PATH"',
    '  done',
    'fi',
    `cd ${shellSingleQuote(wslWorkDir)} && ${toolRelCmd}${quotedArgs ? ` ${quotedArgs}` : ''}`,
  ].join('\n');

  const res = spawnSync('wsl.exe', ['-e', 'bash', '-lc', bashCmd], {
    encoding: 'utf8',
    timeout: timeoutMs,
    windowsHide: true,
    shell: false,
  });

  const combined = `${res.stdout || ''}\n${res.stderr || ''}`
    .replace(/\0/g, '')
    .trim();

  if (
    res.error ||
    res.status === null ||
    res.status === 126 ||
    res.status === 127 ||
    /Wsl\/|E_ACCESSDENIED/i.test(combined)
  ) {
    return { ran: false, status: null, output: '' };
  }

  return {
    ran: true,
    status: res.status,
    output: truncateOutput(combined),
  };
}

/**
 * Run ESLint (`--no-warn-ignored --max-warnings 0`) on a single file under `apps/web/`.
 * Falls back to WSL on Windows when `node_modules` uses WSL symlinks.
 * @param {string} relToWeb
 * @param {string} repoRoot
 * @param {number} [timeoutMs=15000]
 * @returns {{ ran: boolean, failed: boolean, output: string }}
 */
export function runWebEslint(relToWeb, repoRoot, timeoutMs = 15000) {
  const webDir = path.join(repoRoot, 'apps', 'web');

  if (isWebNodeModulesReadableNatively(repoRoot)) {
    const eslintBin = path.join(
      webDir,
      'node_modules',
      'eslint',
      'bin',
      'eslint.js',
    );
    if (!fs.existsSync(eslintBin)) {
      return { ran: false, failed: false, output: '' };
    }
    const res = spawnSync(
      process.execPath,
      [eslintBin, '--no-warn-ignored', '--max-warnings', '0', relToWeb],
      {
        cwd: webDir,
        encoding: 'utf8',
        timeout: timeoutMs,
        windowsHide: true,
      },
    );
    if (res.error || res.status === null) {
      return { ran: false, failed: false, output: '' };
    }
    return {
      ran: true,
      failed: res.status === 1,
      output: truncateOutput(`${res.stdout || ''}\n${res.stderr || ''}`),
    };
  }

  if (process.platform === 'win32') {
    const posixRel = relToWeb.split(path.sep).join('/');
    const wsl = runWslNodeTool(
      toWslPath(webDir),
      './node_modules/.bin/eslint',
      ['--no-warn-ignored', '--max-warnings', '0', posixRel],
      timeoutMs,
    );
    if (!wsl.ran) {
      return { ran: false, failed: false, output: '' };
    }
    return {
      ran: true,
      failed: wsl.status === 1,
      output: wsl.output,
    };
  }

  return { ran: false, failed: false, output: '' };
}

/**
 * Run TypeScript typecheck (`tsc --noEmit`) under `apps/web/`.
 * Falls back to WSL on Windows when `node_modules` uses WSL symlinks.
 * @param {string} repoRoot
 * @param {number} [timeoutMs=25000]
 * @returns {{ ran: boolean, failed: boolean, output: string }}
 */
export function runWebTypecheck(repoRoot, timeoutMs = 25000) {
  const webDir = path.join(repoRoot, 'apps', 'web');

  if (isWebNodeModulesReadableNatively(repoRoot)) {
    const tscBin = path.join(
      webDir,
      'node_modules',
      'typescript',
      'bin',
      'tsc',
    );
    if (!fs.existsSync(tscBin)) {
      return { ran: false, failed: false, output: '' };
    }
    const res = spawnSync(process.execPath, [tscBin, '--noEmit'], {
      cwd: webDir,
      encoding: 'utf8',
      timeout: timeoutMs,
      windowsHide: true,
    });
    if (res.error || res.status === null) {
      return { ran: false, failed: false, output: '' };
    }
    return {
      ran: true,
      failed: res.status !== 0,
      output: truncateOutput(`${res.stdout || ''}\n${res.stderr || ''}`),
    };
  }

  if (process.platform === 'win32') {
    const wsl = runWslNodeTool(
      toWslPath(webDir),
      './node_modules/.bin/tsc',
      ['--noEmit'],
      timeoutMs,
    );
    if (!wsl.ran) {
      return { ran: false, failed: false, output: '' };
    }
    const failed = wsl.status !== 0 && /error TS\d+:/i.test(wsl.output);
    return {
      ran: true,
      failed,
      output: wsl.output,
    };
  }

  return { ran: false, failed: false, output: '' };
}

/**
 * Flatten nested JSON object keys into dot-separated paths.
 * @param {unknown} obj
 * @param {string} [prefix='']
 * @returns {string[]}
 */
export function flattenKeys(obj, prefix = '') {
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
    return prefix ? [prefix] : [];
  }
  const keys = [];
  for (const [k, v] of Object.entries(obj)) {
    const next = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      keys.push(...flattenKeys(v, next));
    } else {
      keys.push(next);
    }
  }
  return keys;
}

/**
 * Verify JSON syntax and en<->vi key parity under `apps/web/messages/`.
 * @param {string} repoRoot
 * @param {string | null} [catalogFileName=null]
 * @returns {{ ok: boolean, errors: string[] }}
 */
export function checkI18nCatalogParity(repoRoot, catalogFileName = null) {
  const messagesDir = path.join(repoRoot, 'apps', 'web', 'messages');
  const enDir = path.join(messagesDir, 'en');
  const viDir = path.join(messagesDir, 'vi');
  const errors = [];

  let files;
  if (catalogFileName) {
    files = [catalogFileName];
  } else {
    const enFiles = fs.existsSync(enDir)
      ? fs.readdirSync(enDir).filter((f) => f.endsWith('.json'))
      : [];
    const viFiles = fs.existsSync(viDir)
      ? fs.readdirSync(viDir).filter((f) => f.endsWith('.json'))
      : [];
    files = Array.from(new Set([...enFiles, ...viFiles])).sort();
  }

  for (const file of files) {
    const enPath = path.join(enDir, file);
    const viPath = path.join(viDir, file);
    const hasEn = fs.existsSync(enPath);
    const hasVi = fs.existsSync(viPath);

    if (!hasEn) {
      errors.push(`${file}: missing English catalog (apps/web/messages/en/${file})`);
      continue;
    }
    if (!hasVi) {
      errors.push(`${file}: missing Vietnamese catalog (apps/web/messages/vi/${file})`);
      continue;
    }

    let enJson;
    let viJson;
    try {
      enJson = JSON.parse(fs.readFileSync(enPath, 'utf8'));
    } catch (err) {
      errors.push(`en/${file}: invalid JSON (${err.message})`);
      continue;
    }
    try {
      viJson = JSON.parse(fs.readFileSync(viPath, 'utf8'));
    } catch (err) {
      errors.push(`vi/${file}: invalid JSON (${err.message})`);
      continue;
    }

    const enKeys = new Set(flattenKeys(enJson));
    const viKeys = new Set(flattenKeys(viJson));

    const missingInVi = [...enKeys].filter((k) => !viKeys.has(k));
    const missingInEn = [...viKeys].filter((k) => !enKeys.has(k));

    if (missingInVi.length > 0) {
      errors.push(`${file}: missing in vi: ${missingInVi.slice(0, 10).join(', ')}${missingInVi.length > 10 ? ` (+${missingInVi.length - 10} more)` : ''}`);
    }
    if (missingInEn.length > 0) {
      errors.push(`${file}: missing in en: ${missingInEn.slice(0, 10).join(', ')}${missingInEn.length > 10 ? ` (+${missingInEn.length - 10} more)` : ''}`);
    }
  }

  return { ok: errors.length === 0, errors };
}
