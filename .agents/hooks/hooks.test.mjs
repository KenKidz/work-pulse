import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import {
  checkI18nCatalogParity,
  checkRedundantComments,
  isWebNodeModulesReadableNatively,
  shellSingleQuote,
} from './lib.mjs';

const REPO_ROOT = path.resolve(import.meta.dirname, '..', '..');
const HOOKS_DIR = import.meta.dirname;

function runHook(scriptName, payload) {
  const scriptPath = path.join(HOOKS_DIR, scriptName);
  const res = spawnSync(process.execPath, [scriptPath], {
    cwd: HOOKS_DIR,
    input: JSON.stringify(payload),
    encoding: 'utf8',
    timeout: 15000,
    windowsHide: true,
  });
  assert.equal(
    res.status,
    0,
    `${scriptName} exited with ${res.status}: ${res.stderr}`,
  );
  return JSON.parse((res.stdout || '').trim() || '{}');
}

function makePayload(toolName, args, extra = {}) {
  return {
    conversationId: 'test-conv',
    workspacePaths: [REPO_ROOT],
    cwd: REPO_ROOT,
    hookEventName: 'PreToolUse',
    toolCall: { id: 'toolu_test', name: toolName, args },
    ...extra,
  };
}

test('pre-tool-guard denies destructive git and shell commands', () => {
  const blockedCommands = [
    'git push --force origin main',
    'git push -f',
    'git reset --hard HEAD~1',
    'git clean -fd',
    'git commit --no-verify -m "skip"',
    'git checkout -- .',
    'git branch -D main',
    'codegraph init',
    'cat .env',
    'Get-Content apps/api/.env',
    'rm -rf .git',
  ];

  for (const cmd of blockedCommands) {
    const out = runHook(
      'pre-tool-guard.mjs',
      makePayload('run_command', { CommandLine: cmd }),
    );
    assert.equal(out.decision, 'deny', `Expected deny for: ${cmd}`);
    assert.ok(out.reason && out.reason.length > 0);
  }
});

test('pre-tool-guard allows safe commands and .env.example', () => {
  const safeCommands = [
    'git status --short',
    'pnpm run test',
    'cat .env.example',
    'git push --force-with-lease origin feat/test',
  ];

  for (const cmd of safeCommands) {
    const out = runHook(
      'pre-tool-guard.mjs',
      makePayload('run_command', { CommandLine: cmd }),
    );
    assert.deepEqual(
      out,
      { decision: 'allow' },
      `Expected { decision: 'allow' } for safe command: ${cmd}`,
    );
  }
});

test('pre-tool-guard protects secret env files, generated files, and committed migrations', () => {
  for (const secretFile of [
    '.env',
    'apps/api/.env',
    'ops/deploy/values.env',
  ]) {
    const readOut = runHook(
      'pre-tool-guard.mjs',
      makePayload('read_file', { Path: path.join(REPO_ROOT, secretFile) }),
    );
    assert.equal(readOut.decision, 'deny', `Expected deny reading ${secretFile}`);

    const editOut = runHook(
      'pre-tool-guard.mjs',
      makePayload('edit_file', { Path: path.join(REPO_ROOT, secretFile) }),
    );
    assert.equal(editOut.decision, 'deny', `Expected deny editing ${secretFile}`);
  }

  assert.deepEqual(
    runHook(
      'pre-tool-guard.mjs',
      makePayload('read_file', { Path: path.join(REPO_ROOT, '.env.example') }),
    ),
    { decision: 'allow' },
  );

  for (const genFile of [
    'packages/api-client/src/users.ts',
    'packages/api-client/src/attendance.ts',
    'packages/api-client/src/index.schemas.ts',
    'contracts/openapi/openapi.json',
  ]) {
    const out = runHook(
      'pre-tool-guard.mjs',
      makePayload('edit_file', { Path: path.join(REPO_ROOT, genFile) }),
    );
    assert.equal(out.decision, 'deny', `Expected deny editing ${genFile}`);
  }

  assert.deepEqual(
    runHook(
      'pre-tool-guard.mjs',
      makePayload('edit_file', {
        Path: path.join(
          REPO_ROOT,
          'packages/api-client/src/mutator/custom-fetch.ts',
        ),
      }),
    ),
    { decision: 'allow' },
  );

  const migrationOut = runHook(
    'pre-tool-guard.mjs',
    makePayload('edit_file', {
      Path: path.join(
        REPO_ROOT,
        'apps/api/alembic/versions/0001_organizations.py',
      ),
    }),
  );
  assert.equal(migrationOut.decision, 'deny');

  assert.deepEqual(
    runHook(
      'pre-tool-guard.mjs',
      makePayload('write_file', {
        Path: path.join(
          REPO_ROOT,
          'apps/api/alembic/versions/9999_new_migration.py',
        ),
      }),
    ),
    { decision: 'allow' },
  );
});

test('post-tool-lint skips errored tool calls and markdown files', () => {
  const errOut = runHook(
    'post-tool-lint.mjs',
    makePayload(
      'edit_file',
      { Path: path.join(REPO_ROOT, 'AGENTS.md') },
      { hookEventName: 'PostToolUse', error: 'tool failed' },
    ),
  );
  assert.deepEqual(errOut, {});

  const mdOut = runHook(
    'post-tool-lint.mjs',
    makePayload(
      'edit_file',
      { Path: path.join(REPO_ROOT, 'AGENTS.md') },
      { hookEventName: 'PostToolUse' },
    ),
  );
  assert.deepEqual(mdOut, {});
});

test('checkI18nCatalogParity passes on repo messages and catches mismatched keys', () => {
  const realResult = checkI18nCatalogParity(REPO_ROOT);
  assert.equal(
    realResult.ok,
    true,
    `Repo i18n parity failed: ${realResult.errors.join('; ')}`,
  );

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'wp-i18n-test-'));
  try {
    const enDir = path.join(tmpDir, 'apps', 'web', 'messages', 'en');
    const viDir = path.join(tmpDir, 'apps', 'web', 'messages', 'vi');
    fs.mkdirSync(enDir, { recursive: true });
    fs.mkdirSync(viDir, { recursive: true });
    fs.writeFileSync(
      path.join(enDir, 'sample.json'),
      JSON.stringify({ title: 'Hi', nested: { a: '1', b: '2' } }),
    );
    fs.writeFileSync(
      path.join(viDir, 'sample.json'),
      JSON.stringify({ title: 'Chao', nested: { a: '1' } }),
    );

    const mismatch = checkI18nCatalogParity(tmpDir, 'sample.json');
    assert.equal(mismatch.ok, false);
    assert.ok(
      mismatch.errors.some((e) => e.includes('nested.b')),
      `Expected missing key nested.b in errors, got: ${mismatch.errors.join('; ')}`,
    );
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});

test('post-tool-lint catches invalid JSON in contracts/.agents', () => {
  const tmpFile = path.join(REPO_ROOT, '.agents', '_tmp_invalid_test.json');
  fs.writeFileSync(tmpFile, '{ invalid json }', 'utf8');
  try {
    const out = runHook(
      'post-tool-lint.mjs',
      makePayload(
        'write_file',
        { Path: tmpFile },
        { hookEventName: 'PostToolUse' },
      ),
    );
    assert.ok(
      typeof out.overwriteResult === 'string' &&
        out.overwriteResult.includes('JSON validation failed'),
    );
  } finally {
    fs.rmSync(tmpFile, { force: true });
  }
});

test('stop-verify-gate allows stop on non-normal termination or active continuation', () => {
  for (const payload of [
    {
      workspacePaths: [REPO_ROOT],
      terminationReason: 'USER_CANCELED',
      continuationActive: false,
      executionNum: 0,
    },
    {
      workspacePaths: [REPO_ROOT],
      terminationReason: 'ERROR',
      continuationActive: false,
      executionNum: 0,
    },
    {
      workspacePaths: [REPO_ROOT],
      terminationReason: 'NO_TOOL_CALL',
      continuationActive: true,
      executionNum: 1,
    },
    {
      workspacePaths: [REPO_ROOT],
      terminationReason: 'NO_TOOL_CALL',
      continuationActive: false,
      executionNum: 1,
    },
  ]) {
    assert.deepEqual(runHook('stop-verify-gate.mjs', payload), {});
  }
});

test('hooks.json, skills.json, and SKILL.md manifests conform to Antigravity schema', () => {
  const hooksJson = JSON.parse(
    fs.readFileSync(path.join(REPO_ROOT, '.agents', 'hooks.json'), 'utf8'),
  );

  for (const [hookName, hookSpec] of Object.entries(hooksJson)) {
    assert.notEqual(
      hookSpec.enabled,
      false,
      `Hook ${hookName} must not be disabled`,
    );
    for (const event of ['PreToolUse', 'PostToolUse']) {
      if (!hookSpec[event]) continue;
      assert.ok(Array.isArray(hookSpec[event]));
      for (const group of hookSpec[event]) {
        assert.equal(typeof group.matcher, 'string');
        assert.ok(Array.isArray(group.hooks));
        for (const h of group.hooks) {
          assert.equal(h.type, 'command');
          const match = /node\s+\.\/(hooks\/[^\s]+)/.exec(h.command);
          assert.ok(match, `Unexpected command: ${h.command}`);
          assert.ok(
            fs.existsSync(path.join(REPO_ROOT, '.agents', match[1])),
            `Missing hook script: ${match[1]}`,
          );
        }
      }
    }
    if (hookSpec.Stop) {
      assert.ok(Array.isArray(hookSpec.Stop));
      for (const h of hookSpec.Stop) {
        assert.equal(h.matcher, undefined, 'Stop hook must be a flat array');
        assert.equal(h.type, 'command');
        const match = /node\s+\.\/(hooks\/[^\s]+)/.exec(h.command);
        assert.ok(match, `Unexpected command: ${h.command}`);
        assert.ok(
          fs.existsSync(path.join(REPO_ROOT, '.agents', match[1])),
          `Missing hook script: ${match[1]}`,
        );
      }
    }
  }

  const skillsJson = JSON.parse(
    fs.readFileSync(path.join(REPO_ROOT, '.agents', 'skills.json'), 'utf8'),
  );
  assert.ok(Array.isArray(skillsJson.entries));
  for (const entry of skillsJson.entries) {
    assert.ok(
      fs.existsSync(path.join(REPO_ROOT, entry.path)),
      `Missing skills path: ${entry.path}`,
    );
  }

  const skillDirs = [
    path.join(REPO_ROOT, '.agents', 'skills'),
    path.join(REPO_ROOT, '.kilo', 'skills'),
  ];
  for (const rootDir of skillDirs) {
    for (const dirent of fs.readdirSync(rootDir, { withFileTypes: true })) {
      if (!dirent.isDirectory()) continue;
      const skillFile = path.join(rootDir, dirent.name, 'SKILL.md');
      assert.ok(fs.existsSync(skillFile), `Missing SKILL.md in ${dirent.name}`);
      const content = fs.readFileSync(skillFile, 'utf8');
      const fmMatch = /^---\r?\n([\s\S]*?)\r?\n---/.exec(content);
      assert.ok(fmMatch, `Missing YAML frontmatter in ${skillFile}`);
      assert.match(fmMatch[1], /^name:\s*\S+/m);
      assert.match(fmMatch[1], /^description:\s*\S+/m);
    }
  }
});

test('shellSingleQuote and isWebNodeModulesReadableNatively behave safely', () => {
  assert.equal(shellSingleQuote("abc'def"), "'abc'\\''def'");
  assert.equal(shellSingleQuote('/mnt/e/work-pulse'), "'/mnt/e/work-pulse'");

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'wp-nm-test-'));
  try {
    assert.equal(isWebNodeModulesReadableNatively(tmpDir), false);
    const nextPkg = path.join(
      tmpDir,
      'apps',
      'web',
      'node_modules',
      'next',
      'package.json',
    );
    fs.mkdirSync(path.dirname(nextPkg), { recursive: true });
    fs.writeFileSync(nextPkg, '{"name":"next"}');
    assert.equal(isWebNodeModulesReadableNatively(tmpDir), true);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});

test('checkRedundantComments flags Python docstrings, multi-line # blocks, banners, and ADR refs', () => {
  const badPy = [
    '"""Module docstring."""',
    'class Foo:',
    '    """Class docstring."""',
    '    pass',
    'def bar(x: int) -> None:',
    '    """Function docstring."""',
    '    # --- section ---',
    '    # line 1',
    '    # line 2',
    '    # See ADR 0019 for details',
    '    return None',
  ].join('\n');

  const res = checkRedundantComments('apps/api/app/sample.py', badPy);
  assert.equal(res.ok, false);
  assert.ok(res.violations.some((v) => v.includes('module docstring')));
  assert.ok(res.violations.some((v) => v.includes('class/function docstring')));
  assert.ok(res.violations.some((v) => v.includes('section divider')));
  assert.ok(res.violations.some((v) => v.includes('multi-line # comment block')));
  assert.ok(res.violations.some((v) => v.includes('ADR/spec/AC reference')));
});

test('checkRedundantComments allows Python SQL triple-quoted strings, directives, and 1-line invariant', () => {
  const goodPy = [
    '#!/usr/bin/env python3',
    'from app.main import app  # noqa: E402',
    'def run_query(client) -> str:',
    '    sql = """',
    '    SELECT 1',
    '    # not a comment',
    '    """',
    '    client.execute("""SELECT 2""")',
    '    # Keep explicit cast for SQLite parity.',
    '    if False:  # pragma: no cover',
    '        return "# literal"',
    '    return sql',
  ].join('\n');

  const res = checkRedundantComments('apps/api/app/sample.py', goodPy);
  assert.deepEqual(res, { ok: true, violations: [] });
});

test('checkRedundantComments flags JS/TS JSDoc, block comments, // runs, banners, and ADR refs', () => {
  const badTs = [
    '/** JSDoc comment */',
    'export function x() {',
    '  /* multi',
    '     line */',
    '  // --- Helpers ---',
    '  // first explanation line',
    '  // second explanation line',
    '  // Matches .ai/features/attendance.md AC3',
    '  return "https://example.com";',
    '}',
  ].join('\n');

  const res = checkRedundantComments('apps/web/features/sample.ts', badTs);
  assert.equal(res.ok, false);
  assert.ok(res.violations.some((v) => v.includes('JSDoc')));
  assert.ok(res.violations.some((v) => v.includes('multi-line block comment')));
  assert.ok(res.violations.some((v) => v.includes('section divider')));
  assert.ok(res.violations.some((v) => v.includes('multi-line // comment block')));
  assert.ok(res.violations.some((v) => v.includes('ADR/spec/AC reference')));
});

test('checkRedundantComments allows JS/TS directives, URLs, regexes, and single-line invariant', () => {
  const goodTs = [
    '/// <reference types="next" />',
    '// eslint-disable-next-line no-console',
    'export const url = "https://example.com//path";',
    'export const re = /\\/\\/not-a-comment/;',
    '// Guard against NaN when server omits duration.',
    'export const n = 1;',
  ].join('\n');

  const res = checkRedundantComments('apps/web/features/sample.ts', goodTs);
  assert.deepEqual(res, { ok: true, violations: [] });
});

test('post-tool-lint flags redundant comments and passes clean code files', () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'wp-comment-hook-'));
  try {
    const pyDir = path.join(tmpDir, 'apps', 'api', 'app');
    fs.mkdirSync(pyDir, { recursive: true });
    const badFile = path.join(pyDir, 'bad.py');
    fs.writeFileSync(badFile, 'def f():\n    """redundant"""\n    pass\n');

    const badOut = runHook('post-tool-lint.mjs', {
      workspacePaths: [tmpDir],
      cwd: tmpDir,
      hookEventName: 'PostToolUse',
      toolCall: { id: 't1', name: 'write_file', args: { Path: badFile } },
    });
    assert.ok(
      typeof badOut.overwriteResult === 'string' &&
        badOut.overwriteResult.includes('Redundant comments detected'),
    );

    const cleanFile = path.join(pyDir, 'clean.py');
    fs.writeFileSync(cleanFile, 'def f() -> None:\n    return None\n');
    const cleanOut = runHook('post-tool-lint.mjs', {
      workspacePaths: [tmpDir],
      cwd: tmpDir,
      hookEventName: 'PostToolUse',
      toolCall: { id: 't2', name: 'write_file', args: { Path: cleanFile } },
    });
    assert.deepEqual(cleanOut, {});
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});
