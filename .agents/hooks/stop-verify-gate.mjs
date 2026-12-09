import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  checkI18nCatalogParity,
  checkRedundantComments,
  isCommentCheckedPath,
  readStdinJson,
  resolveRepoRoot,
  runRuffCheck,
  runWebTypecheck,
  truncateOutput,
  writeJson,
} from './lib.mjs';

function getDirtyPaths(repoRoot) {
  const res = spawnSync('git', ['status', '--porcelain'], {
    cwd: repoRoot,
    encoding: 'utf8',
    timeout: 3000,
    windowsHide: true,
  });
  if (res.status !== 0 || !res.stdout) return [];

  const paths = [];
  for (const line of res.stdout.split(/\r?\n/)) {
    if (line.length < 4) continue;
    let rawPath = line.slice(3).trim();
    const arrowIdx = rawPath.indexOf(' -> ');
    if (arrowIdx !== -1) {
      rawPath = rawPath.slice(arrowIdx + 4).trim();
    }
    if (rawPath.startsWith('"') && rawPath.endsWith('"')) {
      rawPath = rawPath.slice(1, -1);
    }
    const posix = rawPath.replace(/\\/g, '/');
    if (posix && fs.existsSync(path.join(repoRoot, posix))) {
      paths.push(posix);
    }
  }
  return paths;
}

export function evaluateStop(payload) {
  if (
    payload?.terminationReason &&
    payload.terminationReason !== 'NO_TOOL_CALL'
  ) {
    return {};
  }
  if (
    payload?.continuationActive === true ||
    (typeof payload?.executionNum === 'number' && payload.executionNum > 0)
  ) {
    return {};
  }

  const repoRoot = resolveRepoRoot(payload);
  const dirtyPaths = getDirtyPaths(repoRoot);
  if (dirtyPaths.length === 0) return {};

  const hooksFiles = [];
  const i18nFiles = [];
  const webFiles = [];
  const pyFiles = [];
  const commentCheckedFiles = [];

  for (const rel of dirtyPaths) {
    if (/\.md$/i.test(rel)) continue;
    if (
      rel.startsWith('.ai/') ||
      rel.startsWith('tasks/') ||
      rel.startsWith('.kilo/') ||
      rel.startsWith('.agents/skills/')
    ) {
      continue;
    }

    if (isCommentCheckedPath(rel)) {
      commentCheckedFiles.push(rel);
    }

    if (
      rel === '.agents/hooks.json' ||
      /^\.agents\/hooks\/[^/]+\.mjs$/.test(rel)
    ) {
      hooksFiles.push(rel);
    } else if (/^apps\/web\/messages\/(?:en|vi)\/[^/]+\.json$/.test(rel)) {
      i18nFiles.push(rel);
    } else if (rel.startsWith('apps/web/')) {
      webFiles.push(rel);
    } else if (/^(?:apps\/api|workers)\/.*\.py$/.test(rel)) {
      pyFiles.push(rel);
    }
  }

  if (
    hooksFiles.length === 0 &&
    i18nFiles.length === 0 &&
    webFiles.length === 0 &&
    pyFiles.length === 0 &&
    commentCheckedFiles.length === 0
  ) {
    return {};
  }

  const failures = [];

  if (commentCheckedFiles.length > 0) {
    const commentFailures = [];
    for (const rel of commentCheckedFiles) {
      const abs = path.join(repoRoot, rel);
      if (!fs.existsSync(abs)) continue;
      const res = checkRedundantComments(rel, fs.readFileSync(abs, 'utf8'));
      if (!res.ok) {
        commentFailures.push(
          `${rel}:\n${res.violations.map((v) => `  - ${v}`).join('\n')}`,
        );
      }
    }
    if (commentFailures.length > 0) {
      failures.push(
        `[redundant comments]\n${truncateOutput(commentFailures.join('\n'))}`,
      );
    }
  }

  if (hooksFiles.length > 0) {
    const hooksJsonPath = path.join(repoRoot, '.agents', 'hooks.json');
    if (fs.existsSync(hooksJsonPath)) {
      try {
        JSON.parse(fs.readFileSync(hooksJsonPath, 'utf8'));
      } catch (err) {
        failures.push(`[hooks.json] Invalid JSON: ${err.message}`);
      }
    }
    const hooksTestPath = path.join(
      repoRoot,
      '.agents',
      'hooks',
      'hooks.test.mjs',
    );
    if (fs.existsSync(hooksTestPath)) {
      const testRes = spawnSync(
        process.execPath,
        ['--test', hooksTestPath],
        {
          cwd: repoRoot,
          encoding: 'utf8',
          timeout: 15000,
          windowsHide: true,
        },
      );
      if (testRes.status !== 0 && testRes.status !== null) {
        failures.push(
          `[hooks.test.mjs]\n${truncateOutput(`${testRes.stdout || ''}\n${testRes.stderr || ''}`)}`,
        );
      }
    }
  }

  if (i18nFiles.length > 0) {
    const parity = checkI18nCatalogParity(repoRoot);
    if (!parity.ok) {
      failures.push(`[i18n parity]\n${parity.errors.join('\n')}`);
    }
  }

  if (webFiles.length > 0) {
    const typecheck = runWebTypecheck(repoRoot, 25000);
    if (typecheck.failed) {
      failures.push(`[web typecheck]\n${typecheck.output}`);
    }
  }

  if (pyFiles.length > 0) {
    const ruff = runRuffCheck(pyFiles, repoRoot, 15000);
    if (ruff.failed) {
      failures.push(`[ruff check]\n${ruff.output}`);
    }
  }

  if (failures.length > 0) {
    return {
      decision: 'continue',
      reason: `WorkPulse verification gate found issues in modified files:\n\n${failures.join('\n\n')}\n\nFix these before finishing.`,
    };
  }

  return {};
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  const payload = readStdinJson();
  writeJson(evaluateStop(payload));
}
