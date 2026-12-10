import { z } from 'zod';
import * as fs from 'fs';
import * as os from 'os';
import * as path from 'path';
import { UnifiedTool } from './registry.js';
import { runLyraCli, resolveTarget, requireExit } from './cli-runner.js';

const analyzeCodebaseSchema = z.object({
  path: z.string().describe("Path to the codebase to analyze"),
  depth: z.enum(['quick', 'standard', 'deep']).default('standard').describe(
    "quick = file, git and pattern scan; standard = full engine analysis (JSON metrics); deep = standard plus complexity and security reports"
  ),
  focusAreas: z.array(z.enum(['complexity', 'security'])).optional().describe(
    "Extra reports to append at any depth: 'complexity' and/or 'security'"
  ),
});

const searchCodeSchema = z.object({
  query: z.string().describe("Text to search for (literal, or a regular expression when regex is true)"),
  path: z.string().default('.').describe("Directory to search"),
  regex: z.boolean().default(false).describe("Treat the query as a regular expression"),
  limit: z.number().default(50).describe("Maximum matches to collect (the CLI prints the first 20)"),
});

const getComplexitySchema = z.object({
  path: z.string().describe("File or directory path"),
});

const getSecurityIssuesSchema = z.object({
  path: z.string().describe("Path to scan"),
});

async function securityReport(target: string, onProgress?: (message: string) => void): Promise<string> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lyra-security-'));
  const reportPath = path.join(dir, 'report.md');
  try {
    // Exit 1 means the scan completed and found failing issues, which is a result, not an error.
    const result = await runLyraCli(['security', target, '--output', reportPath], onProgress);
    const summary = requireExit(result, [0, 1], 'Security scan');
    const report = fs.existsSync(reportPath) ? fs.readFileSync(reportPath, 'utf-8') : '';
    return report || summary;
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

async function complexityReport(target: string, onProgress?: (message: string) => void): Promise<string> {
  return requireExit(await runLyraCli(['complexity', target], onProgress), [0], 'Complexity analysis');
}

export const analyzeCodebaseTool: UnifiedTool = {
  name: "analyze-codebase",
  description: "Analyze a local codebase with the Lyra Intel engine: file, line, AST, dependency, git and pattern metrics. Deep depth adds complexity and security reports.",
  zodSchema: analyzeCodebaseSchema,
  prompt: {
    description: "Analyze a codebase and get insights about structure, dependencies, complexity, and security issues",
  },
  category: 'analysis',
  execute: async (args, onProgress) => {
    const { path: rawPath, depth, focusAreas } = args as z.infer<typeof analyzeCodebaseSchema>;
    const target = resolveTarget(rawPath);
    const sections: string[] = [];

    if (depth === 'quick') {
      sections.push(requireExit(await runLyraCli(['scan', target], onProgress), [0], 'Quick scan'));
    } else {
      const json = requireExit(await runLyraCli(['analyze', target, '--json'], onProgress), [0], 'Analysis');
      sections.push(`Metrics for ${target}:\n${json}`);
    }

    const extras = new Set<string>(focusAreas ?? []);
    if (depth === 'deep') {
      extras.add('complexity');
      extras.add('security');
    }
    if (extras.has('complexity')) {
      sections.push(await complexityReport(target, onProgress));
    }
    if (extras.has('security')) {
      sections.push(await securityReport(target, onProgress));
    }

    return sections.join('\n\n');
  }
};

export const searchCodeTool: UnifiedTool = {
  name: "search-code",
  description: "Search a local directory for code matching a literal string or regular expression, returning file paths, line numbers and matching lines",
  zodSchema: searchCodeSchema,
  prompt: {
    description: "Search the codebase for code matching your query",
  },
  category: 'search',
  execute: async (args, onProgress) => {
    const { query, path: rawPath, regex, limit } = args as z.infer<typeof searchCodeSchema>;
    const target = resolveTarget(rawPath);
    const cliArgs = ['search', query, target, '--max-results', String(limit)];
    if (regex) {
      cliArgs.push('--regex');
    }
    return requireExit(await runLyraCli(cliArgs, onProgress), [0], 'Search');
  }
};

export const getComplexityTool: UnifiedTool = {
  name: "get-complexity",
  description: "Get cyclomatic complexity and maintainability metrics for a file or directory, with the most complex functions listed",
  zodSchema: getComplexitySchema,
  prompt: {
    description: "Analyze code complexity metrics",
  },
  category: 'metrics',
  execute: async (args, onProgress) => {
    const { path: rawPath } = args as z.infer<typeof getComplexitySchema>;
    return complexityReport(resolveTarget(rawPath), onProgress);
  }
};

export const getSecurityIssuesTool: UnifiedTool = {
  name: "get-security-issues",
  description: "Scan a local path for security issues (code patterns, hardcoded secrets, dependency advisories) and return the findings report with severity, file, line and CWE",
  zodSchema: getSecurityIssuesSchema,
  prompt: {
    description: "Find security issues in code",
  },
  category: 'security',
  execute: async (args, onProgress) => {
    const { path: rawPath } = args as z.infer<typeof getSecurityIssuesSchema>;
    return securityReport(resolveTarget(rawPath), onProgress);
  }
};
