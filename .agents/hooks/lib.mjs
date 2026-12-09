import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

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

export function writeJson(obj) {
  process.stdout.write(`${JSON.stringify(obj)}\n`);
}

export function resolveRepoRoot(payload) {
  const candidate =
    (Array.isArray(payload?.workspacePaths) && payload.workspacePaths[0]) ||
    payload?.cwd;
  if (typeof candidate === 'string' && candidate.trim()) {
    return path.resolve(candidate.trim());
  }
  return path.resolve(import.meta.dirname, '..', '..');
}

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

export function isGeneratedPath(relPath) {
  if (!relPath) return false;
  if (relPath === 'contracts/openapi/openapi.json') return true;
  return (
    relPath.startsWith('packages/api-client/src/') &&
    !relPath.startsWith('packages/api-client/src/mutator/')
  );
}

export function isAlembicRevisionPath(relPath) {
  if (!relPath) return false;
  if (!/^apps\/api\/alembic\/versions\/[^/]+\.py$/.test(relPath)) return false;
  return path.posix.basename(relPath) !== '__init__.py';
}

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

export function toWslPath(winPath) {
  const normalized = path.resolve(winPath).replace(/\\/g, '/');
  const match = /^([A-Za-z]):\/(.*)$/.exec(normalized);
  if (!match) return normalized;
  return `/mnt/${match[1].toLowerCase()}/${match[2]}`;
}

export function truncateOutput(text, maxChars = 2500) {
  const trimmed = (text || '').trim();
  if (trimmed.length <= maxChars) return trimmed;
  return `${trimmed.slice(0, maxChars)}\n... (truncated)`;
}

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

export function shellSingleQuote(str) {
  return `'${String(str).replace(/'/g, "'\\''")}'`;
}

export function isWebNodeModulesReadableNatively(repoRoot) {
  return fs.existsSync(
    path.join(repoRoot, 'apps', 'web', 'node_modules', 'next', 'package.json'),
  );
}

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

const COMMENT_CHECK_PATH_RE =
  /^(?:apps\/web|apps\/api|workers|tests|scripts|packages\/api-client\/src\/mutator|\.agents\/hooks)\/.*\.(?:py|ts|tsx|js|jsx|mjs|cjs|css)$/;

const PY_DIRECTIVE_RE =
  /^#\s*(?:noqa(?:\b|:)|type:\s*ignore\b|pyright:|ruff:|pragma:\s*no\s+cover\b|fmt:\s*(?:off|on|skip)\b|isort:|mypy:|pylint:)/i;
const PY_ENCODING_RE = /coding[:=]\s*[-\w.]+/;
const JS_DIRECTIVE_RE =
  /^(?:\/\/|\/\*+)\s*(?:eslint-disable|eslint-enable|eslint\b|global\b|@ts-expect-error|@ts-ignore|@ts-nocheck|@ts-check|@vitest-environment|prettier-ignore|v8 ignore|istanbul ignore|c8 ignore|\/\s*<reference\b)/i;
const CSS_DIRECTIVE_RE = /^\/\*\s*stylelint-/i;
const SECTION_DIVIDER_RE = /^(?:#|\/\/|\/\*+)\s*[-=*]{3,}/;
const DOC_REF_RE =
  /\b(?:ADR\s+\d{4}|Decision\s*#\d+|AC\d+|Phase\s+\d)\b|\.ai\/(?:features|decisions|conventions|security|architecture|domain)\b/i;

export function isCommentCheckedPath(relPath) {
  if (!relPath) return false;
  const norm = relPath.replace(/\\/g, '/');
  if (
    isGeneratedPath(norm) ||
    isAlembicRevisionPath(norm) ||
    norm === 'apps/web/next-env.d.ts'
  ) {
    return false;
  }
  return norm === 'playwright.config.ts' || COMMENT_CHECK_PATH_RE.test(norm);
}

function isIdentChar(ch) {
  return (
    (ch >= 'a' && ch <= 'z') ||
    (ch >= 'A' && ch <= 'Z') ||
    (ch >= '0' && ch <= '9') ||
    ch === '_'
  );
}

function checkPythonComments(content) {
  const violations = [];
  const len = content.length;
  let i = 0;
  let line = 1;
  let lineStart = 0;

  let parenDepth = 0;
  let seenCode = false;
  let atStmtStart = true;
  let inHeader = false;
  let headerDepth = 0;
  let afterHeaderColon = false;

  let hashRunStart = 0;
  let hashRunLast = 0;
  let hashRunReported = false;

  const resetHashRun = () => {
    hashRunStart = 0;
    hashRunLast = 0;
    hashRunReported = false;
  };

  while (i < len) {
    const ch = content[i];

    if (ch === '\n') {
      line++;
      lineStart = i + 1;
      i++;
      if (parenDepth === 0) atStmtStart = true;
      continue;
    }

    if (ch === ' ' || ch === '\t' || ch === '\r') {
      i++;
      continue;
    }

    if (ch === '#') {
      const before = content.slice(lineStart, i);
      const isFullLine = /^[ \t]*$/.test(before);
      let end = content.indexOf('\n', i);
      if (end === -1) end = len;
      const comment = content.slice(i, end).replace(/\r$/, '');
      const isDirective =
        (line === 1 && comment.startsWith('#!')) ||
        (line <= 2 && PY_ENCODING_RE.test(comment)) ||
        PY_DIRECTIVE_RE.test(comment);

      if (isDirective) {
        resetHashRun();
      } else {
        if (SECTION_DIVIDER_RE.test(comment)) {
          violations.push(
            `line ${line}: decorative section divider comment is forbidden`,
          );
        } else if (DOC_REF_RE.test(comment)) {
          violations.push(
            `line ${line}: ADR/spec/AC reference comment is forbidden; .ai/ docs are the single source of truth`,
          );
        }

        if (isFullLine) {
          if (hashRunLast === line - 1) {
            hashRunLast = line;
            if (!hashRunReported) {
              violations.push(
                `line ${hashRunStart}: multi-line # comment block is forbidden`,
              );
              hashRunReported = true;
            }
          } else {
            hashRunStart = line;
            hashRunLast = line;
            hashRunReported = false;
          }
        } else {
          resetHashRun();
        }
      }

      i = end;
      continue;
    }

    resetHashRun();

    let strPrefix = '';
    let strStart = i;
    if (
      (ch === 'r' ||
        ch === 'R' ||
        ch === 'u' ||
        ch === 'U' ||
        ch === 'f' ||
        ch === 'F' ||
        ch === 'b' ||
        ch === 'B') &&
      i + 1 < len
    ) {
      const c1 = content[i + 1];
      if (c1 === '"' || c1 === "'") {
        strPrefix = ch.toLowerCase();
        strStart = i + 1;
      } else if (
        i + 2 < len &&
        (content[i + 2] === '"' || content[i + 2] === "'") &&
        /^(?:fr|rf|br|rb)$/i.test(content.slice(i, i + 2))
      ) {
        strPrefix = content.slice(i, i + 2).toLowerCase();
        strStart = i + 2;
      }
    }

    const qChar = content[strStart];
    if (
      (strPrefix !== '' || ch === '"' || ch === "'") &&
      (qChar === '"' || qChar === "'")
    ) {
      const startLine = line;
      const isTriple =
        content[strStart + 1] === qChar && content[strStart + 2] === qChar;
      const delimLen = isTriple ? 3 : 1;
      let j = strStart + delimLen;

      while (j < len) {
        const sc = content[j];
        if (sc === '\\') {
          if (j + 1 < len && content[j + 1] === '\n') {
            line++;
            lineStart = j + 2;
          }
          j += 2;
          continue;
        }
        if (sc === '\n') {
          line++;
          lineStart = j + 1;
          if (!isTriple) {
            j++;
            break;
          }
          j++;
          continue;
        }
        if (isTriple) {
          if (
            content[j] === qChar &&
            content[j + 1] === qChar &&
            content[j + 2] === qChar
          ) {
            j += 3;
            break;
          }
        } else if (sc === qChar) {
          j++;
          break;
        }
        j++;
      }

      const isDocstringCandidate =
        (strPrefix === '' || strPrefix === 'r' || strPrefix === 'u') &&
        (!seenCode || afterHeaderColon);

      if (isDocstringCandidate) {
        let k = j;
        while (k < len && (content[k] === ' ' || content[k] === '\t')) k++;
        const nextCh = k < len ? content[k] : '';
        if (
          nextCh === '' ||
          nextCh === '\n' ||
          nextCh === '\r' ||
          nextCh === '#' ||
          nextCh === ';'
        ) {
          const kind = !seenCode ? 'module' : 'class/function';
          violations.push(
            `line ${startLine}: ${kind} docstring is forbidden; .ai/ docs are the single source of truth`,
          );
        }
      }

      seenCode = true;
      atStmtStart = false;
      afterHeaderColon = false;
      i = j;
      continue;
    }

    if (ch === '\\' && i + 1 < len && (content[i + 1] === '\n' || (content[i + 1] === '\r' && content[i + 2] === '\n'))) {
      if (content[i + 1] === '\r') i += 3;
      else i += 2;
      line++;
      lineStart = i;
      continue;
    }

    if (ch === '(' || ch === '[' || ch === '{') {
      parenDepth++;
      if (inHeader) headerDepth++;
      seenCode = true;
      atStmtStart = false;
      afterHeaderColon = false;
      i++;
      continue;
    }

    if (ch === ')' || ch === ']' || ch === '}') {
      if (parenDepth > 0) parenDepth--;
      if (inHeader && headerDepth > 0) headerDepth--;
      seenCode = true;
      atStmtStart = false;
      afterHeaderColon = false;
      i++;
      continue;
    }

    if (ch === ':') {
      if (inHeader && headerDepth === 0) {
        inHeader = false;
        afterHeaderColon = true;
      } else {
        afterHeaderColon = false;
      }
      atStmtStart = true;
      seenCode = true;
      i++;
      continue;
    }

    if (ch === ';') {
      if (parenDepth === 0) atStmtStart = true;
      afterHeaderColon = false;
      seenCode = true;
      i++;
      continue;
    }

    if (isIdentChar(ch) && !(ch >= '0' && ch <= '9')) {
      let j = i + 1;
      while (j < len && isIdentChar(content[j])) j++;
      const word = content.slice(i, j);
      if (atStmtStart && parenDepth === 0) {
        if (word === 'def' || word === 'class') {
          inHeader = true;
          headerDepth = 0;
          afterHeaderColon = false;
        } else if (word === 'async') {
          let k = j;
          while (k < len && (content[k] === ' ' || content[k] === '\t')) k++;
          if (
            content.slice(k, k + 3) === 'def' &&
            !isIdentChar(content[k + 3] || '')
          ) {
            inHeader = true;
            headerDepth = 0;
            afterHeaderColon = false;
          }
        } else {
          afterHeaderColon = false;
        }
      } else {
        afterHeaderColon = false;
      }
      seenCode = true;
      atStmtStart = false;
      i = j;
      continue;
    }

    seenCode = true;
    atStmtStart = false;
    afterHeaderColon = false;
    i++;
  }

  return violations;
}

const REGEX_PRECEDING_KEYWORDS = new Set([
  'return',
  'throw',
  'case',
  'delete',
  'void',
  'typeof',
  'in',
  'instanceof',
  'new',
  'else',
  'do',
  'await',
  'yield',
  'of',
]);

function checkJsComments(content) {
  const violations = [];
  const len = content.length;
  let i = 0;
  let line = 1;
  let lineStart = 0;

  let canStartRegex = true;
  const templateBraceStack = [];

  let slashRunStart = 0;
  let slashRunLast = 0;
  let slashRunReported = false;

  const resetSlashRun = () => {
    slashRunStart = 0;
    slashRunLast = 0;
    slashRunReported = false;
  };

  while (i < len) {
    const ch = content[i];

    if (ch === '\n') {
      line++;
      lineStart = i + 1;
      i++;
      continue;
    }

    if (ch === ' ' || ch === '\t' || ch === '\r') {
      i++;
      continue;
    }

    if (ch === '/' && content[i + 1] === '/') {
      const before = content.slice(lineStart, i);
      const prevSlice = content.slice(Math.max(0, i - 8), i);
      if (/(?:https?|wss?|file):$/i.test(prevSlice)) {
        i += 2;
        continue;
      }

      const isFullLine = /^[ \t]*$/.test(before);
      let end = content.indexOf('\n', i);
      if (end === -1) end = len;
      const comment = content.slice(i, end).replace(/\r$/, '');

      if (JS_DIRECTIVE_RE.test(comment)) {
        resetSlashRun();
      } else {
        if (SECTION_DIVIDER_RE.test(comment)) {
          violations.push(
            `line ${line}: decorative section divider comment is forbidden`,
          );
        } else if (DOC_REF_RE.test(comment)) {
          violations.push(
            `line ${line}: ADR/spec/AC reference comment is forbidden; .ai/ docs are the single source of truth`,
          );
        }

        if (isFullLine) {
          if (slashRunLast === line - 1) {
            slashRunLast = line;
            if (!slashRunReported) {
              violations.push(
                `line ${slashRunStart}: multi-line // comment block is forbidden`,
              );
              slashRunReported = true;
            }
          } else {
            slashRunStart = line;
            slashRunLast = line;
            slashRunReported = false;
          }
        } else {
          resetSlashRun();
        }
      }

      i = end;
      continue;
    }

    if (ch === '/' && content[i + 1] === '*') {
      resetSlashRun();
      const startLine = line;
      const isJsdoc = content[i + 2] === '*' && content[i + 3] !== '/';
      let j = i + 2;
      while (j < len && !(content[j] === '*' && content[j + 1] === '/')) {
        if (content[j] === '\n') {
          line++;
          lineStart = j + 1;
        }
        j++;
      }
      if (j < len) j += 2;
      const endLine = line;
      const comment = content.slice(i, j);

      if (!JS_DIRECTIVE_RE.test(comment)) {
        if (isJsdoc) {
          violations.push(
            `line ${startLine}: JSDoc block is forbidden; .ai/ docs are the single source of truth`,
          );
        } else if (endLine > startLine) {
          violations.push(
            `line ${startLine}: multi-line block comment is forbidden`,
          );
        } else if (SECTION_DIVIDER_RE.test(comment)) {
          violations.push(
            `line ${startLine}: decorative section divider comment is forbidden`,
          );
        } else if (DOC_REF_RE.test(comment)) {
          violations.push(
            `line ${startLine}: ADR/spec/AC reference comment is forbidden; .ai/ docs are the single source of truth`,
          );
        }
      }

      i = j;
      continue;
    }

    resetSlashRun();

    if (ch === "'" || ch === '"') {
      let j = i + 1;
      while (j < len) {
        if (content[j] === '\\') {
          if (content[j + 1] === '\n') {
            line++;
            lineStart = j + 2;
          }
          j += 2;
          continue;
        }
        if (content[j] === '\n') {
          line++;
          lineStart = j + 1;
          j++;
          break;
        }
        if (content[j] === ch) {
          j++;
          break;
        }
        j++;
      }
      canStartRegex = false;
      i = j;
      continue;
    }

    if (ch === '`') {
      let j = i + 1;
      while (j < len) {
        if (content[j] === '\\') {
          if (content[j + 1] === '\n') {
            line++;
            lineStart = j + 2;
          }
          j += 2;
          continue;
        }
        if (content[j] === '\n') {
          line++;
          lineStart = j + 1;
          j++;
          continue;
        }
        if (content[j] === '$' && content[j + 1] === '{') {
          templateBraceStack.push(1);
          j += 2;
          canStartRegex = true;
          break;
        }
        if (content[j] === '`') {
          j++;
          canStartRegex = false;
          break;
        }
        j++;
      }
      i = j;
      continue;
    }

    if (ch === '{' && templateBraceStack.length > 0) {
      templateBraceStack[templateBraceStack.length - 1]++;
      canStartRegex = true;
      i++;
      continue;
    }

    if (ch === '}' && templateBraceStack.length > 0) {
      templateBraceStack[templateBraceStack.length - 1]--;
      if (templateBraceStack[templateBraceStack.length - 1] === 0) {
        templateBraceStack.pop();
        let j = i + 1;
        while (j < len) {
          if (content[j] === '\\') {
            if (content[j + 1] === '\n') {
              line++;
              lineStart = j + 2;
            }
            j += 2;
            continue;
          }
          if (content[j] === '\n') {
            line++;
            lineStart = j + 1;
            j++;
            continue;
          }
          if (content[j] === '$' && content[j + 1] === '{') {
            templateBraceStack.push(1);
            j += 2;
            canStartRegex = true;
            break;
          }
          if (content[j] === '`') {
            j++;
            canStartRegex = false;
            break;
          }
          j++;
        }
        i = j;
        continue;
      }
    }

    if (ch === '/' && canStartRegex) {
      let j = i + 1;
      let inClass = false;
      while (j < len) {
        const rc = content[j];
        if (rc === '\\') {
          j += 2;
          continue;
        }
        if (rc === '\n') break;
        if (rc === '[') inClass = true;
        else if (rc === ']') inClass = false;
        else if (rc === '/' && !inClass) {
          j++;
          while (j < len && isIdentChar(content[j])) j++;
          break;
        }
        j++;
      }
      canStartRegex = false;
      i = j;
      continue;
    }

    if (isIdentChar(ch) || ch === '$') {
      let j = i + 1;
      while (j < len && (isIdentChar(content[j]) || content[j] === '$')) j++;
      const word = content.slice(i, j);
      canStartRegex = REGEX_PRECEDING_KEYWORDS.has(word);
      i = j;
      continue;
    }

    if (ch === ')' || ch === ']') {
      canStartRegex = false;
    } else if (
      (ch === '+' && content[i + 1] === '+') ||
      (ch === '-' && content[i + 1] === '-')
    ) {
      canStartRegex = false;
      i += 2;
      continue;
    } else {
      canStartRegex = true;
    }

    i++;
  }

  return violations;
}

function checkCssComments(content) {
  const violations = [];
  const len = content.length;
  let i = 0;
  let line = 1;
  let inSingle = false;
  let inDouble = false;

  while (i < len) {
    const ch = content[i];
    if (ch === '\n') {
      line++;
      i++;
      continue;
    }
    if (inSingle) {
      if (ch === '\\') {
        if (content[i + 1] === '\n') line++;
        i += 2;
        continue;
      }
      if (ch === "'") inSingle = false;
      i++;
      continue;
    }
    if (inDouble) {
      if (ch === '\\') {
        if (content[i + 1] === '\n') line++;
        i += 2;
        continue;
      }
      if (ch === '"') inDouble = false;
      i++;
      continue;
    }
    if (ch === "'") {
      inSingle = true;
      i++;
      continue;
    }
    if (ch === '"') {
      inDouble = true;
      i++;
      continue;
    }
    if (ch === '/' && content[i + 1] === '*') {
      const startLine = line;
      let j = i + 2;
      while (j < len && !(content[j] === '*' && content[j + 1] === '/')) {
        if (content[j] === '\n') line++;
        j++;
      }
      if (j < len) j += 2;
      const endLine = line;
      const comment = content.slice(i, j);
      if (!CSS_DIRECTIVE_RE.test(comment)) {
        if (endLine > startLine) {
          violations.push(
            `line ${startLine}: multi-line block comment is forbidden`,
          );
        } else if (SECTION_DIVIDER_RE.test(comment)) {
          violations.push(
            `line ${startLine}: decorative section divider comment is forbidden`,
          );
        } else if (DOC_REF_RE.test(comment)) {
          violations.push(
            `line ${startLine}: ADR/spec/AC reference comment is forbidden; .ai/ docs are the single source of truth`,
          );
        }
      }
      i = j;
      continue;
    }
    i++;
  }

  return violations;
}

export function checkRedundantComments(relPath, content) {
  if (!isCommentCheckedPath(relPath) || typeof content !== 'string') {
    return { ok: true, violations: [] };
  }
  const ext = path.extname(relPath).toLowerCase();
  let violations = [];
  if (ext === '.py') {
    violations = checkPythonComments(content);
  } else if (ext === '.css') {
    violations = checkCssComments(content);
  } else {
    violations = checkJsComments(content);
  }
  return { ok: violations.length === 0, violations };
}
