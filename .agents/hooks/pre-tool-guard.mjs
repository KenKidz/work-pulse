import { pathToFileURL } from 'node:url';
import {
  extractCommandLine,
  extractFilePath,
  isAlembicRevisionPath,
  isEnvSecretPath,
  isGeneratedPath,
  isGitTracked,
  readStdinJson,
  resolveRepoRoot,
  toRepoRelativePosix,
  writeJson,
} from './lib.mjs';

const READ_WRITE_TOOLS = new Set([
  'read_file',
  'view_file',
  'edit_file',
  'write_file',
  'write_to_file',
  'replace_file_content',
  'multi_replace_file_content',
]);

const WRITE_TOOLS = new Set([
  'edit_file',
  'write_file',
  'write_to_file',
  'replace_file_content',
  'multi_replace_file_content',
]);

const COMMAND_RULES = [
  {
    pattern: /\bgit\s+(?:-[A-Za-z0-9=]+\s+)*reset\s+(?:[^\n|;&]*\s)?--hard\b/i,
    reason:
      'Blocked by WorkPulse harness: `git reset --hard` discards uncommitted work. Ask the user or use a safer alternative.',
  },
  {
    pattern:
      /\bgit\s+(?:-[A-Za-z0-9=]+\s+)*clean\b[^\n|;&]*(?:\s-[a-zA-Z]*f[a-zA-Z]*\b|\s--force\b)/i,
    reason:
      'Blocked by WorkPulse harness: `git clean -f` permanently deletes untracked files.',
  },
  {
    pattern:
      /\bgit\s+(?:-[A-Za-z0-9=]+\s+)*push\b[^\n|;&]*(?:\s-f\b|\s--force\b(?!-with-lease))/i,
    reason:
      'Blocked by WorkPulse harness: force-pushing (`git push -f/--force`) can overwrite remote history.',
  },
  {
    pattern:
      /\bgit\s+(?:-[A-Za-z0-9=]+\s+)*(?:checkout\s+--\s+\.(?:\s|$)|restore\s+(?:--staged\s+)?\.(?:\s|$))/i,
    reason:
      'Blocked by WorkPulse harness: discarding all working-tree changes (`git checkout -- .` / `git restore .`) is blocked.',
  },
  {
    pattern:
      /\bgit\s+(?:-[A-Za-z0-9=]+\s+)*branch\s+-D\s+(?:main|master)\b/i,
    reason:
      'Blocked by WorkPulse harness: deleting the `main` or `master` branch is blocked.',
  },
  {
    pattern:
      /\bgit\s+(?:-[A-Za-z0-9=]+\s+)*(?:commit|push)\b[^\n|;&]*--no-verify\b|\bgit\s+(?:-[A-Za-z0-9=]+\s+)*commit\b[^\n|;&]*\s-n\b/i,
    reason:
      'Blocked by WorkPulse harness: `--no-verify` bypasses repository hooks and quality gates.',
  },
  {
    pattern:
      /\brm\s+-(?:[a-zA-Z]*r[a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*r)[a-zA-Z]*\s+(?:\/(?:\s|$)|~(?:\s|$)|\.git(?:\/|\s|$))/i,
    reason:
      'Blocked by WorkPulse harness: destructive recursive deletion targeting `/`, `~`, or `.git`.',
  },
  {
    pattern:
      /\bRemove-Item\b[^\n|;&]*\.git\b[^\n|;&]*-Recurse\b|\bRemove-Item\b[^\n|;&]*-Recurse\b[^\n|;&]*\.git\b/i,
    reason:
      'Blocked by WorkPulse harness: recursive `Remove-Item` targeting `.git` is blocked.',
  },
  {
    pattern: /\bcodegraph\s+init\b/i,
    reason:
      'Blocked by WorkPulse harness: AGENTS.md forbids running `codegraph init`.',
  },
  {
    pattern:
      /\b(?:cat|type|Get-Content|gc|head|tail|more|less|sed|awk|grep|Select-String)\b[^\n]*?(?:^|[\s"'/\\])(?:\.env(?:\.(?!example\b|sample\b|template\b)[a-zA-Z0-9_-]+)?|ops[/\\]deploy[/\\]values\.env)(?:$|[\s"';|&])/i,
    reason:
      'Blocked by WorkPulse harness: reading secret `.env` or `ops/deploy/values.env` files via shell is blocked. Use `.env.example` instead.',
  },
];

/**
 * Evaluate a `PreToolUse` payload and return `{}` or `{ decision: 'deny', reason }`.
 * @param {Record<string, any>} payload
 * @returns {{ decision?: string, reason?: string }}
 */
export function evaluatePreToolUse(payload) {
  const toolName = payload?.toolCall?.name || '';
  const args = payload?.toolCall?.args || {};
  const repoRoot = resolveRepoRoot(payload);

  if (toolName === 'run_command') {
    const cmd = extractCommandLine(args);
    if (!cmd) return { decision: 'allow' };
    for (const rule of COMMAND_RULES) {
      if (rule.pattern.test(cmd)) {
        return { decision: 'deny', reason: rule.reason };
      }
    }
    return { decision: 'allow' };
  }

  if (READ_WRITE_TOOLS.has(toolName)) {
    const filePath = extractFilePath(args);
    const relPath = toRepoRelativePosix(filePath, repoRoot);
    if (!relPath) return { decision: 'allow' };

    if (isEnvSecretPath(relPath)) {
      return {
        decision: 'deny',
        reason: `Blocked by WorkPulse harness: do not read or edit secret env file (${relPath}). Use .env.example or ask the user to update secrets.`,
      };
    }

    if (WRITE_TOOLS.has(toolName)) {
      if (isGeneratedPath(relPath)) {
        return {
          decision: 'deny',
          reason: `Blocked by WorkPulse harness: ${relPath} is generated. Run 'make gen-api' instead of hand-editing.`,
        };
      }
      if (isAlembicRevisionPath(relPath) && isGitTracked(relPath, repoRoot)) {
        return {
          decision: 'deny',
          reason: `Blocked by WorkPulse harness: ${relPath} is a committed Alembic migration. Migrations are append-only; create a new revision instead.`,
        };
      }
    }
  }

  return { decision: 'allow' };
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  const payload = readStdinJson();
  writeJson(evaluatePreToolUse(payload));
}
