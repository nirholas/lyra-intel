/**
 * Runs the Lyra Intel Python CLI (cli.py) so MCP tools return real analysis output.
 *
 * The npm package ships only the MCP bridge. The engine lives in the Python
 * repository, so the bridge needs a clone: set LYRA_REPO_PATH to its root
 * (default: the parent of the current directory when it contains cli.py).
 * Set LYRA_PYTHON to pick the interpreter (default: python3).
 */

import { spawn } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';

export interface CliResult {
  stdout: string;
  stderr: string;
  code: number;
}

export function resolveRepoRoot(): string {
  const candidates = [
    process.env.LYRA_REPO_PATH,
    path.resolve(process.cwd(), '..'),
    process.cwd(),
  ].filter((c): c is string => Boolean(c));

  for (const candidate of candidates) {
    if (fs.existsSync(path.join(candidate, 'cli.py'))) {
      return candidate;
    }
  }

  throw new Error(
    'Lyra Intel engine not found. Clone https://github.com/nirholas/lyra-intel, install it ' +
      '(pip install -e .), and set LYRA_REPO_PATH to the clone so this tool can run cli.py.'
  );
}

export async function runLyraCli(args: string[], onProgress?: (message: string) => void): Promise<CliResult> {
  const root = resolveRepoRoot();
  const python = process.env.LYRA_PYTHON || 'python3';

  onProgress?.(`Running: cli.py ${args.join(' ')}`);

  return new Promise((resolve, reject) => {
    const proc = spawn(python, ['cli.py', ...args], {
      cwd: root,
      env: { ...process.env, PYTHONPATH: [root, process.env.PYTHONPATH].filter(Boolean).join(path.delimiter) },
    });

    let stdout = '';
    let stderr = '';
    proc.stdout.on('data', (data: Buffer) => {
      stdout += data.toString();
    });
    proc.stderr.on('data', (data: Buffer) => {
      stderr += data.toString();
    });
    proc.on('error', (err: Error) => {
      reject(new Error(`Failed to start ${python}: ${err.message}. Set LYRA_PYTHON to a Python 3.10+ interpreter.`));
    });
    proc.on('close', (code: number | null) => {
      resolve({ stdout, stderr, code: code ?? 1 });
    });
  });
}

/** Resolves a user-supplied path against the caller's working directory. */
export function resolveTarget(target: string): string {
  const resolved = path.resolve(target);
  if (!fs.existsSync(resolved)) {
    throw new Error(`Path not found: ${resolved}`);
  }
  return resolved;
}

/** Throws with the CLI's own error text when it exited with a code the caller does not accept. */
export function requireExit(result: CliResult, accepted: number[], what: string): string {
  if (!accepted.includes(result.code)) {
    const detail = (result.stderr || result.stdout).trim().split('\n').slice(-5).join('\n');
    throw new Error(`${what} failed (exit ${result.code}): ${detail}`);
  }
  return result.stdout.trim();
}
