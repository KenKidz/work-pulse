import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  checkI18nCatalogParity,
  extractFilePath,
  readStdinJson,
  resolveRepoRoot,
  runRuffCheck,
  runWebEslint,
  toRepoRelativePosix,
  writeJson,
} from './lib.mjs';

/**
 * Evaluate a `PostToolUse` payload and return `{}` or `{ overwriteResult }`.
 * @param {Record<string, any>} payload
 * @returns {{ overwriteResult?: string }}
 */
export function evaluatePostToolUse(payload) {
  if (payload?.error) return {};

  const repoRoot = resolveRepoRoot(payload);
  const filePath = extractFilePath(payload?.toolCall?.args);
  const relPath = toRepoRelativePosix(filePath, repoRoot);
  if (!relPath) return {};

  const absPath = path.join(repoRoot, relPath);
  if (!fs.existsSync(absPath)) return {};

  // 1. i18n catalog parity + JSON syntax
  const i18nMatch = /^apps\/web\/messages\/(?:en|vi)\/([^/]+\.json)$/.exec(
    relPath,
  );
  if (i18nMatch) {
    const parity = checkI18nCatalogParity(repoRoot, i18nMatch[1]);
    if (!parity.ok) {
      return {
        overwriteResult: `Edit saved to ${relPath}, but i18n catalog check failed:\n${parity.errors.join('\n')}\nFix JSON syntax / en<->vi key parity before proceeding.`,
      };
    }
    return {};
  }

  // 2. Web JS/TS ESLint
  if (/^apps\/web\/.*\.(?:ts|tsx|js|jsx|mjs|cjs)$/.test(relPath)) {
    const relToWeb = path.relative(path.join(repoRoot, 'apps', 'web'), absPath);
    const eslint = runWebEslint(relToWeb, repoRoot, 15000);
    if (eslint.failed) {
      return {
        overwriteResult: `Edit saved to ${relPath}, but ESLint failed:\n\n${eslint.output}\n\nFix these lint issues before proceeding.`,
      };
    }
    return {};
  }

  // 3. Python Ruff lint
  if (/^(?:apps\/api|workers)\/.*\.py$/.test(relPath)) {
    const ruff = runRuffCheck([relPath], repoRoot, 10000);
    if (ruff.failed) {
      return {
        overwriteResult: `Edit saved to ${relPath}, but Ruff failed:\n\n${ruff.output}\n\nFix these lint issues before proceeding.`,
      };
    }
    return {};
  }

  // 4. JSON syntax check for contracts and .agents config
  if (/^(?:contracts\/.*|\.agents\/.*)\.json$/.test(relPath)) {
    try {
      JSON.parse(fs.readFileSync(absPath, 'utf8'));
    } catch (err) {
      return {
        overwriteResult: `Edit saved to ${relPath}, but JSON validation failed:\n${err.message}`,
      };
    }
    return {};
  }

  return {};
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  const payload = readStdinJson();
  writeJson(evaluatePostToolUse(payload));
}
