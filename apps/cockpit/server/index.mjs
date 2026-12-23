import { createServer } from 'node:http';
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const COCKPIT_ROOT = resolve(__dirname, '..');
const REPO_ROOT = resolve(COCKPIT_ROOT, '..', '..');
const DIST_DIR = join(COCKPIT_ROOT, 'dist');
const PORT = Number(process.env.COCKPIT_PORT || 4175);

function listFiles(dir, extFilter) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir)
    .filter((f) => !f.startsWith('.') && (!extFilter || extFilter.some((e) => f.endsWith(e))))
    .sort()
    .map((name) => {
      const full = join(dir, name);
      const st = statSync(full);
      return { name, path: full.replace(`${REPO_ROOT}/`, ''), size: st.size, mtime: st.mtime.toISOString() };
    });
}

function readJsonSafe(filePath) {
  try {
    return JSON.parse(readFileSync(filePath, 'utf-8'));
  } catch {
    return null;
  }
}

function resolvePythonBin() {
  const venvPy = join(REPO_ROOT, '.venv', 'bin', 'python');
  return existsSync(venvPy) ? venvPy : 'python3';
}

function buildSnapshot() {
  const graphPath = join(REPO_ROOT, 'delivery-graph', 'graph.json');
  const graph = readJsonSafe(graphPath) || { demands: [], requirements: [], tracks: [], nodes: [], gaps: [] };

  const intentwise = {
    drafts: listFiles(join(REPO_ROOT, '.intentwise', 'drafts'), ['.md']),
    ready: listFiles(join(REPO_ROOT, '.intentwise', 'ready'), ['.md']),
    active: listFiles(join(REPO_ROOT, '.intentwise', 'active'), ['.md']),
    completed: listFiles(join(REPO_ROOT, '.intentwise', 'completed'), ['.md']),
  };

  const whyloom = {
    initialized: existsSync(join(REPO_ROOT, 'whyloom.yaml')),
    indexed: existsSync(join(REPO_ROOT, '.whyloom', 'cache', 'graph.sqlite')),
    decisions: listFiles(join(REPO_ROOT, '.whyloom', 'decisions'), ['.md']),
    constraints: listFiles(join(REPO_ROOT, '.whyloom', 'constraints'), ['.md']),
  };

  const rawNotes = listFiles(join(REPO_ROOT, 'docs', 'raw_notes'), ['.md', '.txt']);
  let intakeInventory = null;
  try {
    const pyBin = resolvePythonBin();
    const rawInv = execFileSync(pyBin, ['scripts/intake-inventory.py', 'scan', '--repo-root', '.'], {
      cwd: REPO_ROOT,
      encoding: 'utf-8',
    });
    intakeInventory = JSON.parse(rawInv);
  } catch {
    intakeInventory = null;
  }
  const archDir = join(REPO_ROOT, 'docs', 'architecture');
  const archSnapshots = existsSync(archDir)
    ? readdirSync(archDir).filter((f) => !f.startsWith('.')).sort().reverse()
    : [];

  const contracts = listFiles(join(REPO_ROOT, 'src', 'databricks_factory', 'contracts'), ['.yaml', '.yml']);
  const resources = listFiles(join(REPO_ROOT, 'resources'), ['.yaml', '.yml']);

  const archflowRoot = join(REPO_ROOT, 'architecture-diagram.html');
  let latestArchivedArchflow = '';
  for (const snap of archSnapshots) {
    const snapDir = join(archDir, snap);
    if (existsSync(snapDir) && statSync(snapDir).isDirectory()) {
      const htmls = readdirSync(snapDir).filter((f) => f.endsWith('.html') && !f.includes('whyloom')).sort();
      if (htmls.length > 0) {
        latestArchivedArchflow = join(snapDir, htmls[0]);
        break;
      }
    }
  }

  const adoSync = readJsonSafe(join(REPO_ROOT, 'delivery-graph', 'sync', 'ado.json')) || {};
  const learnings = listFiles(join(REPO_ROOT, 'delivery-graph', 'learnings'), ['.md']);

  let recentCommits = [];
  try {
    const rawLog = execFileSync(
      'git',
      ['-C', REPO_ROOT, 'log', '-n', '15', '--pretty=format:%h|%ad|%s', '--date=short'],
      { encoding: 'utf-8' }
    );
    recentCommits = rawLog
      .trim()
      .split('\n')
      .filter(Boolean)
      .map((line) => {
        const [hash, date, ...rest] = line.split('|');
        return { hash, date, subject: rest.join('|') };
      });
  } catch {
    recentCommits = [];
  }

  const weeklyDir = join(REPO_ROOT, 'docs', 'reports', 'weekly');
  const latestWeeklyExec = join(weeklyDir, 'latest-executive-slides.html');
  const latestWeeklyTech = join(weeklyDir, 'latest-technical-status.md');
  const weekly = {
    hasExecutive: existsSync(latestWeeklyExec),
    hasTechnical: existsSync(latestWeeklyTech),
    technicalMarkdown: existsSync(latestWeeklyTech) ? readFileSync(latestWeeklyTech, 'utf-8') : '',
    weeks: existsSync(weeklyDir)
      ? readdirSync(weeklyDir).filter((f) => /^\d{4}-W\d{2}$/.test(f)).sort().reverse()
      : [],
  };

  const embeds = {
    dgeViewer: existsSync(join(REPO_ROOT, 'delivery-graph', 'view', 'index.html')),
    whyloomMap: existsSync(join(REPO_ROOT, 'docs', 'architecture', 'initial-whyloom-map.html')) ||
      existsSync(join(REPO_ROOT, 'docs', 'architecture', 'latest-whyloom-map.html')),
    archflow: existsSync(archflowRoot) || Boolean(latestArchivedArchflow),
    weeklyExec: existsSync(latestWeeklyExec),
  };

  const archflowGuard = {
    hasUnarchivedRoot: existsSync(archflowRoot),
    status: existsSync(archflowRoot) ? 'NEEDS_VERSIONING' : 'CLEAN',
  };

  return {
    generatedAt: new Date().toISOString(),
    repoRoot: REPO_ROOT,
    framework: 'DGE-IF (Databricks)',
    graph,
    intentwise,
    whyloom,
    learnings,
    adoSync,
    recentCommits,
    weekly,
    archflowGuard,
    intakeInventory,
    rawNotes,
    archSnapshots,
    databricks: {
      hasBundle: existsSync(join(REPO_ROOT, 'databricks.yml')),
      hasAzurePipelines: existsSync(join(REPO_ROOT, 'azure-pipelines.yml')),
      hasFinOpsBudget: existsSync(join(REPO_ROOT, 'src', 'databricks_factory', 'contracts', 'finops_budget.yaml')),
      contracts,
      resources,
    },
    embeds,
  };
}

function runCommand(bin, args) {
  return new Promise((resolvePromise) => {
    const startedAt = Date.now();
    const child = spawn(bin, args, {
      cwd: REPO_ROOT,
      env: { ...process.env, BRIEF_SPEC_HOME: '/tmp/brief-spec-dge' },
    });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk) => { stdout += chunk.toString(); });
    child.stderr.on('data', (chunk) => { stderr += chunk.toString(); });
    child.on('error', (err) => {
      resolvePromise({ ok: false, code: -1, durationMs: Date.now() - startedAt, stdout, stderr: String(err) });
    });
    child.on('close', (code) => {
      resolvePromise({ ok: code === 0, code, durationMs: Date.now() - startedAt, stdout, stderr });
    });
  });
}

async function handleAction(body) {
  const { action, param } = body || {};
  const py = resolvePythonBin();
  const wl = join(REPO_ROOT, '.venv', 'bin', 'whyloom');

  switch (action) {
    case 'dge-validate':
      return runCommand('npx', ['dge', 'validate']);
    case 'dge-status':
      return runCommand('npx', ['dge', 'status', '--save']);
    case 'whyloom-doctor':
      return runCommand(wl, ['doctor']);
    case 'whyloom-index':
      return runCommand(wl, ['index']);
    case 'whyloom-map':
      return runCommand(wl, ['map', '--output', 'docs/architecture/latest-whyloom-map.html']);
    case 'whyloom-context':
      return runCommand(wl, ['context', String(param || 'orders medallion revenue').slice(0, 200)]);
    case 'whyloom-impact':
      return runCommand(wl, ['impact', String(param || 'src/databricks_factory/transformations/orders_medallion.py').slice(0, 200)]);
    case 'pytest':
      return runCommand(py, ['-m', 'pytest', '-v']);
    case 'dq-gate':
      return runCommand(py, ['src/databricks_factory/quality/dq_runner.py', '--contract', 'src/databricks_factory/contracts/orders_contract.yaml']);
    case 'finops-gate':
      return runCommand(py, ['src/databricks_factory/finops/finops_gate.py', '--repo-root', '.', '--budget', 'src/databricks_factory/contracts/finops_budget.yaml']);
    case 'ado-sync':
      return runCommand('npx', ['dge', 'sync', 'ado', '--org', 'databricks-factory', '--project', 'fabrica-dge-if', '--area', 'DataEngineering', '--iteration', 'Sprint-01']);
    case 'secrets-scan':
      return runCommand('bash', ['.github/hooks/secrets-scanner/scan-secrets.sh']);
    case 'onboard-brownfield':
      return runCommand('bash', ['scripts/onboard-existing.sh']);
    case 'compound-refresh':
      return runCommand('bash', ['scripts/compound-and-refresh.sh']);
    case 'weekly-generate':
      return runCommand(py, ['scripts/generate-weekly-status.py', '--repo-root', '.', '--days', '7']);
    case 'archflow-guard':
      return runCommand(py, ['scripts/validate-archflow-versioning.py', '--repo-root', '.']);
    case 'archflow-archive': {
      const demId = String(param || 'DEM-001').replace(/[^A-Za-z0-9_-]/g, '') || 'DEM-001';
      return runCommand('bash', ['scripts/archive-delivery.sh', demId, 'slides']);
    }
    case 'intake-scan':
      return runCommand(py, ['scripts/intake-inventory.py', 'delta-brief', '--repo-root', '.']);
    case 'intake-mark': {
      const contractId = String(param || 'IW-001').replace(/[^A-Za-z0-9_-]/g, '') || 'IW-001';
      return runCommand(py, ['scripts/intake-inventory.py', 'mark-processed', '--repo-root', '.', '--contract', contractId]);
    }
    case 'pbi-gate':
      return runCommand(py, ['scripts/pbi-tmdl-gate.py', '--project-dir', 'bi/orders_executive', '--strict']);
    case 'pbi-regression':
      return runCommand(py, ['scripts/pbi-regression.py', 'run-suite', '--project-dir', 'bi/orders_executive']);
    case 'pbi-parity':
      return runCommand(py, ['src/databricks_factory/metrics/metric_parity.py', '--repo-root', '.']);
    case 'pbi-migrate':
      return runCommand(py, ['scripts/pbi-to-html.py', '--repo-root', '.', '--project-dir', 'bi/orders_executive']);
    case 'dabs-validate':
      return runCommand('databricks', ['bundle', 'validate', '--strict', '--target', 'dev']);
    default:
      return { ok: false, code: 400, durationMs: 0, stdout: '', stderr: `Ação não permitida: ${action}` };
  }
}

function sendJson(res, status, data) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(data));
}

function readBody(req) {
  return new Promise((resolvePromise, reject) => {
    let raw = '';
    req.on('data', (c) => { raw += c; if (raw.length > 200_000) reject(new Error('Payload too large')); });
    req.on('end', () => {
      try { resolvePromise(raw ? JSON.parse(raw) : {}); } catch (e) { reject(e); }
    });
  });
}

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.json': 'application/json; charset=utf-8',
};

const server = createServer(async (req, res) => {
  const url = new URL(req.url || '/', `http://127.0.0.1:${PORT}`);

  if (req.method === 'GET' && url.pathname === '/api/health') {
    return sendJson(res, 200, { ok: true, framework: 'DGE-IF', repoRoot: REPO_ROOT });
  }

  if (req.method === 'GET' && url.pathname === '/api/snapshot') {
    return sendJson(res, 200, buildSnapshot());
  }

  if (req.method === 'GET' && url.pathname === '/api/file') {
    const rel = url.searchParams.get('path') || '';
    const safe = resolve(REPO_ROOT, rel);
    if (!safe.startsWith(REPO_ROOT) || !existsSync(safe) || statSync(safe).isDirectory()) {
      return sendJson(res, 404, { error: 'Arquivo não encontrado' });
    }
    const content = readFileSync(safe, 'utf-8');
    return sendJson(res, 200, { path: rel, content });
  }

  if (req.method === 'POST' && url.pathname === '/api/raw-note') {
    try {
      const { slug, title, content, folder } = await readBody(req);
      const cleanSlug = String(slug || title || 'nova-demanda')
        .toLowerCase()
        .replace(/[^a-z0-9-]+/g, '-')
        .replace(/^-|-$/g, '') || 'nova-demanda';
      const cleanFolder = String(folder || '')
        .split('/')
        .map((seg) => seg.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-|-$/g, ''))
        .filter(Boolean)
        .join('/');
      const dir = cleanFolder
        ? join(REPO_ROOT, 'docs', 'raw_notes', cleanFolder)
        : join(REPO_ROOT, 'docs', 'raw_notes');
      mkdirSync(dir, { recursive: true });
      const filePath = join(dir, `${cleanSlug}.md`);
      const body = `# ${title || cleanSlug}\n\n${content || ''}\n`;
      writeFileSync(filePath, body, 'utf-8');
      const relOut = cleanFolder ? `docs/raw_notes/${cleanFolder}/${cleanSlug}.md` : `docs/raw_notes/${cleanSlug}.md`;
      return sendJson(res, 201, { ok: true, path: relOut });
    } catch (e) {
      return sendJson(res, 400, { ok: false, error: String(e) });
    }
  }

  if (req.method === 'POST' && url.pathname === '/api/ado-link') {
    try {
      const { parentId, nodeId, adoTaskId, org, project } = await readBody(req);
      const py = resolvePythonBin();
      const args = ['scripts/ado-link-sync.py', '--repo-root', '.'];
      if (parentId) args.push('--parent-id', String(parentId).trim());
      if (org) args.push('--org', String(org).trim());
      if (project) args.push('--project', String(project).trim());
      if (nodeId && adoTaskId) args.push('--link', `${String(nodeId).trim()}=${String(adoTaskId).trim()}`);
      const result = await runCommand(py, args);
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 400, { ok: false, stderr: String(e) });
    }
  }

  if (req.method === 'POST' && url.pathname === '/api/actions/run') {
    try {
      const body = await readBody(req);
      const result = await handleAction(body);
      return sendJson(res, 200, result);
    } catch (e) {
      return sendJson(res, 400, { ok: false, stderr: String(e) });
    }
  }

  if (req.method === 'GET' && url.pathname.startsWith('/api/embed/')) {
    const kind = url.pathname.replace('/api/embed/', '');
    let target = '';
    if (kind === 'dge-viewer') {
      target = join(REPO_ROOT, 'delivery-graph', 'view', 'index.html');
    } else if (kind === 'whyloom-map') {
      const latest = join(REPO_ROOT, 'docs', 'architecture', 'latest-whyloom-map.html');
      const init = join(REPO_ROOT, 'docs', 'architecture', 'initial-whyloom-map.html');
      target = existsSync(latest) ? latest : init;
    } else if (kind === 'weekly-exec') {
      target = join(REPO_ROOT, 'docs', 'reports', 'weekly', 'latest-executive-slides.html');
    } else if (kind === 'pbi-migrated') {
      target = join(REPO_ROOT, 'docs', 'architecture', 'pbi-migrated-dashboard.html');
    } else if (kind === 'archflow') {
      const rootHtml = join(REPO_ROOT, 'architecture-diagram.html');
      if (existsSync(rootHtml)) {
        target = rootHtml;
      } else {
        const archDir = join(REPO_ROOT, 'docs', 'architecture');
        const snaps = existsSync(archDir) ? readdirSync(archDir).filter((f) => f.startsWith('v')).sort().reverse() : [];
        for (const s of snaps) {
          const d = join(archDir, s);
          if (statSync(d).isDirectory()) {
            const match = readdirSync(d).find((f) => f.endsWith('.html') && !f.includes('whyloom'));
            if (match) { target = join(d, match); break; }
          }
        }
      }
    }
    if (!target || !existsSync(target)) {
      res.writeHead(404, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end('<html><body style="background:#0d1117;color:#c9d1d9;font-family:sans-serif;padding:24px;"><h3>Artefato ainda não gerado</h3><p>Execute o comando correspondente na barra de ações ou no agente CLI para gerar este visual.</p></body></html>');
      return;
    }
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(readFileSync(target));
    return;
  }

  // Static production dist fallback
  if (existsSync(DIST_DIR)) {
    const relPath = url.pathname === '/' ? 'index.html' : url.pathname.replace(/^\//, '');
    const candidate = resolve(DIST_DIR, relPath);
    if (candidate.startsWith(DIST_DIR) && existsSync(candidate) && !statSync(candidate).isDirectory()) {
      res.writeHead(200, { 'Content-Type': MIME[extname(candidate)] || 'application/octet-stream' });
      res.end(readFileSync(candidate));
      return;
    }
    const indexHtml = join(DIST_DIR, 'index.html');
    if (existsSync(indexHtml)) {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end(readFileSync(indexHtml));
      return;
    }
  }

  sendJson(res, 404, { error: 'Not found' });
});

if (process.argv.includes('--smoke')) {
  const snap = buildSnapshot();
  console.log(JSON.stringify({
    ok: true,
    framework: snap.framework,
    demandsCount: (snap.graph.demands || []).length,
    nodesCount: (snap.graph.nodes || []).length,
    intakeOk: Boolean(snap.intakeInventory && snap.intakeInventory.ok),
    archflowStatus: snap.archflowGuard.status,
  }));
  process.exit(0);
}

const HOST = process.env.HOST || '127.0.0.1';
server.listen(PORT, HOST, () => {
  console.log(`Cockpit DGE-IF API em http://${HOST}:${PORT} (repo: ${REPO_ROOT})`);
});
