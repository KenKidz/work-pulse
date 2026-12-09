import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  checkI18nCatalogParity,
  checkRedundantComments,
  extractFilePath,
  isCommentCheckedPath,
  readStdinJson,
  resolveRepoRoot,
  runRuffCheck,
  runWebEslint,
  toRepoRelativePosix,
  writeJson,
} from './lib.mjs';

export function evaluatePostToolUse(payload) {
  if (payload?.error) return {};

  const repoRoot = resolveRepoRoot(payload);
  const filePath = extractFilePath(payload?.toolCall?.args);
  const relPath = toRepoRelativePosix(filePath, repoRoot);
  if (!relPath) return {};

  const absPath = path.join(repoRoot, relPath);
  if (!fs.existsSync(absPath)) return {};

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

  const issues = [];

  if (/^apps\/web\/.*\.(?:ts|tsx|js|jsx|mjs|cjs)$/.test(relPath)) {
    const relToWeb = path.relative(path.join(repoRoot, 'apps', 'web'), absPath);
    const eslint = runWebEslint(relToWeb, repoRoot, 15000);
    if (eslint.failed) {
      issues.push(`ESLint failed:\n\n${eslint.output}`);
    }
  } else if (/^(?:apps\/api|workers)\/.*\.py$/.test(relPath)) {
    const ruff = runRuffCheck([relPath], repoRoot, 10000);
    if (ruff.failed) {
      issues.push(`Ruff failed:\n\n${ruff.output}`);
    }
  }

  if (isCommentCheckedPath(relPath)) {
    const content = fs.readFileSync(absPath, 'utf8');
    const commentCheck = checkRedundantComments(relPath, content);
    if (!commentCheck.ok) {
      issues.push(
        `Redundant comments detected (.ai/ docs are the single source of truth — remove docstrings/JSDoc, multi-line comment blocks, section dividers, and ADR/spec references):\n${commentCheck.violations.map((v) => `- ${v}`).join('\n')}`,
      );
    }
  }

  if (issues.length > 0) {
    return {
      overwriteResult: `Edit saved to ${relPath}, but checks failed:\n\n${issues.join('\n\n')}\n\nFix these issues before proceeding.`,
    };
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
