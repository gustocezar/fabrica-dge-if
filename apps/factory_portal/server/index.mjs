import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const PORTAL_ROOT = resolve(__dirname, '..');
const REPO_ROOT = existsSync(join(PORTAL_ROOT, 'scripts')) ? PORTAL_ROOT : resolve(PORTAL_ROOT, '..', '..');
const PUBLIC_DIR = join(PORTAL_ROOT, 'public');
const BI_DIST_DIR = join(REPO_ROOT, 'apps', 'orders_bi_app', 'dist');
const COCKPIT_DIST_DIR = join(REPO_ROOT, 'apps', 'cockpit', 'dist');
const ARCH_DIR = join(REPO_ROOT, 'docs', 'architecture');
const WEEKLY_DIR = join(REPO_ROOT, 'docs', 'reports', 'weekly');

const PORT = Number(process.env.DATABRICKS_APP_PORT || process.env.PORTAL_PORT || process.env.PORT || 4185);
const HOST = process.env.HOST || (process.env.DATABRICKS_APP_PORT ? '0.0.0.0' : '127.0.0.1');
const IS_DATABRICKS_APP = Boolean(process.env.DATABRICKS_APP_PORT || process.env.FACTORY_RUNTIME === 'databricks-apps');
const UC_VOLUME_STATE_BASE = process.env.FACTORY_STATE_DIR && process.env.FACTORY_STATE_DIR.startsWith('/Volumes/')
  ? process.env.FACTORY_STATE_DIR.replace(/\/$/, '')
  : '';
const USE_UC_FILES_API = Boolean(UC_VOLUME_STATE_BASE && process.env.DATABRICKS_HOST);

function resolveWritableStateDir() {
  const raw = process.env.FACTORY_STATE_DIR;
  if (raw) {
    try {
      mkdirSync(raw, { recursive: true });
      return { dir: resolve(raw), mode: raw.startsWith('/Volumes/') ? 'unity-catalog-volume' : 'external-state-dir' };
    } catch {
      const fb = join(tmpdir(), 'factory-portal-state');
      mkdirSync(fb, { recursive: true });
      return { dir: fb, mode: USE_UC_FILES_API ? 'databricks-uc-volume-files-api' : 'databricks-app-container-state' };
    }
  }
  return { dir: REPO_ROOT, mode: 'local-git-workspace' };
}
const { dir: STATE_DIR, mode: PERSISTENCE_MODE } = resolveWritableStateDir();

const DEFS_PATH = existsSync(join(REPO_ROOT, 'apps', 'orders_bi_app', 'config', 'metric-views', 'definitions.json'))
  ? join(REPO_ROOT, 'apps', 'orders_bi_app', 'config', 'metric-views', 'definitions.json')
  : join(PORTAL_ROOT, 'config', 'metric-views', 'definitions.json');
const DEFINITIONS = JSON.parse(readFileSync(DEFS_PATH, 'utf-8'));
const METRIC_DEF = {
  ...DEFINITIONS.metricViews.orders_executive,
  source:
    process.env.METRIC_VIEW_SOURCE ||
    (process.env.FACTORY_CATALOG && process.env.FACTORY_SCHEMA
      ? `${process.env.FACTORY_CATALOG}.${process.env.FACTORY_SCHEMA}.orders_executive_metrics`
      : DEFINITIONS.metricViews.orders_executive.source),
};

const COUNTRY_CURRENCY = { BR: 'BRL', US: 'USD', MX: 'MXN' };
const DEMO_EXAMPLE_BRL_FX_RATES = { BRL: 1.0, USD: 5.0, MXN: 0.29 };

export function buildCurrencyAggregation(byCountry, ytdByCountry = null, singleYtdTotal = 0, options = {}) {
  const demoMode = Boolean(options?.demoMode);
  const enriched = byCountry.map((c) => {
    const currency = c.currency || COUNTRY_CURRENCY[c.country] || c.country;
    return { ...c, currency };
  });
  const ccyMap = new Map();
  let totalGrossBrl = 0;
  let totalNetBrl = 0;
  let allBrlConverted = enriched.length > 0;
  let usedExampleRates = false;
  const missingFx = [];

  for (const row of enriched) {
    const cur = ccyMap.get(row.currency) || {
      currency: row.currency,
      countries: [],
      grossRevenue: 0,
      netRevenue: 0,
      completedOrders: 0,
      netRevenueYtd: 0,
    };
    if (!cur.countries.includes(row.country)) cur.countries.push(row.country);
    cur.grossRevenue += row.gross;
    cur.netRevenue += row.net;
    cur.completedOrders += row.orders;
    if (ytdByCountry && row.country in ytdByCountry) {
      cur.netRevenueYtd += ytdByCountry[row.country];
    }
    ccyMap.set(row.currency, cur);

    if (
      typeof row.grossBrl === 'number' &&
      typeof row.netBrl === 'number' &&
      Number.isFinite(row.grossBrl) &&
      Number.isFinite(row.netBrl)
    ) {
      totalGrossBrl += row.grossBrl;
      totalNetBrl += row.netBrl;
    } else if (demoMode && row.currency in DEMO_EXAMPLE_BRL_FX_RATES) {
      const rate = DEMO_EXAMPLE_BRL_FX_RATES[row.currency];
      totalGrossBrl += row.gross * rate;
      totalNetBrl += row.net * rate;
      usedExampleRates = true;
    } else {
      allBrlConverted = false;
      const label = `${row.country} (${row.currency})`;
      if (!missingFx.includes(label)) missingFx.push(label);
    }
  }
  const byCurrency = [...ccyMap.values()]
    .map((c) => ({
      currency: c.currency,
      country: c.countries.join(','),
      grossRevenue: c.grossRevenue,
      netRevenue: c.netRevenue,
      completedOrders: c.completedOrders,
      averageTicket: c.completedOrders ? c.netRevenue / c.completedOrders : 0,
      netMarginPct: c.grossRevenue ? c.netRevenue / c.grossRevenue : 0,
      netRevenueYtd: ytdByCountry ? c.netRevenueYtd : (ccyMap.size === 1 ? singleYtdTotal : null),
    }))
    .sort((a, b) => b.netRevenue - a.netRevenue);

  const currenciesPresent = byCurrency.map((c) => c.currency).sort();
  const mixedCurrencies = currenciesPresent.length > 1;
  const totalOrders = enriched.reduce((s, r) => s + r.orders, 0);
  const catalogPrefix = String(METRIC_DEF.source || 'main.orders_medallion_dev.orders_executive_metrics').split('.')[0] || 'main';
  const consolidatedBrlReason = allBrlConverted
    ? null
    : enriched.length === 0
      ? 'Sem registros no filtro selecionado.'
      : `Taxa FX ausente para ${missingFx.join(', ')}. Consolidado em BRL bloqueado até disponibilização da cotação histórica.`;
  const consolidatedBrl = allBrlConverted
    ? {
        currency: 'BRL',
        isExampleRates: usedExampleRates,
        fxSource: usedExampleRates
          ? 'main.reference_fx.bcb_ptax_daily_rates (taxa de exemplo — modo demonstração)'
          : `${catalogPrefix}.reference_fx.bcb_ptax_daily_rates (BCB PTAX USD + Frankfurter/BCE MXN)`,
        grossRevenue: Math.round(totalGrossBrl * 100) / 100,
        netRevenue: Math.round(totalNetBrl * 100) / 100,
        discountAmount: Math.round((totalGrossBrl - totalNetBrl) * 100) / 100,
        completedOrders: totalOrders,
        averageTicket: totalOrders ? totalNetBrl / totalOrders : 0,
        netMarginPct: totalGrossBrl ? totalNetBrl / totalGrossBrl : 0,
      }
    : null;

  const summary = mixedCurrencies
    ? {
        currency: null,
        mixedCurrencies: true,
        grossRevenue: null,
        netRevenue: null,
        completedOrders: totalOrders,
        averageTicket: null,
        netMarginPct: null,
        netRevenueYtd: null,
      }
    : {
        currency: currenciesPresent[0] || null,
        mixedCurrencies: false,
        grossRevenue: byCurrency[0]?.grossRevenue ?? 0,
        netRevenue: byCurrency[0]?.netRevenue ?? 0,
        completedOrders: totalOrders,
        averageTicket: byCurrency[0]?.averageTicket ?? 0,
        netMarginPct: byCurrency[0]?.netMarginPct ?? 0,
        netRevenueYtd: byCurrency[0]?.netRevenueYtd ?? 0,
      };

  return {
    byCountry: enriched,
    byCurrency,
    currenciesPresent,
    mixedCurrencies,
    consolidatedBrl,
    consolidatedBrlReason,
    currencyNotice: mixedCurrencies
      ? (consolidatedBrl
        ? `Moedas nativas distintas (${currenciesPresent.join(', ')}): soma bruta bloqueada; exibição por moeda nativa e consolidado em BRL (BCB PTAX USD + Frankfurter/BCE MXN${usedExampleRates ? ' — taxa de exemplo' : ''}).`
        : `Moedas nativas distintas (${currenciesPresent.join(', ')}): soma bruta bloqueada; ${consolidatedBrlReason}`)
      : null,
    summary,
  };
}

export const GOLD_ROWS = [
  { order_date: '2026-01-15', order_year: 2026, country_code: 'BR', completed_orders: 640, gross_revenue: 248000, net_revenue: 223200 },
  { order_date: '2026-02-18', order_year: 2026, country_code: 'BR', completed_orders: 780, gross_revenue: 292000, net_revenue: 262800 },
  { order_date: '2026-01-20', order_year: 2026, country_code: 'US', completed_orders: 470, gross_revenue: 202000, net_revenue: 183820 },
  { order_date: '2026-02-22', order_year: 2026, country_code: 'US', completed_orders: 510, gross_revenue: 218000, net_revenue: 198380 },
  { order_date: '2026-02-10', order_year: 2026, country_code: 'MX', completed_orders: 510, gross_revenue: 190000, net_revenue: 169100 },
  { order_date: '2025-11-12', order_year: 2025, country_code: 'BR', completed_orders: 1180, gross_revenue: 430000, net_revenue: 382700 },
  { order_date: '2025-12-05', order_year: 2025, country_code: 'US', completed_orders: 810, gross_revenue: 340000, net_revenue: 306000 },
];

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.json': 'application/json; charset=utf-8',
  '.pbit': 'application/octet-stream',
};

function resolvePythonBin() {
  const venvPy = join(REPO_ROOT, '.venv', 'bin', 'python');
  return existsSync(venvPy) ? venvPy : 'python3';
}

function resolveWhyloomBin() {
  const venvWl = join(REPO_ROOT, '.venv', 'bin', 'whyloom');
  return existsSync(venvWl) ? venvWl : 'whyloom';
}

function listFiles(dir, extFilter) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir)
    .filter((f) => !f.startsWith('.') && (!extFilter || extFilter.some((e) => f.endsWith(e))))
    .sort()
    .map((name) => {
      const full = join(dir, name);
      const st = statSync(full);
      return { name, path: full.replace(`${REPO_ROOT}/`, ''), size: st.size, mtime: st.mtime.toISOString(), isDir: st.isDirectory() };
    });
}

function listFilesRecursive(dir, extFilter, out = []) {
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir).sort()) {
    if (name.startsWith('.')) continue;
    const full = join(dir, name);
    const st = statSync(full);
    if (st.isDirectory()) {
      listFilesRecursive(full, extFilter, out);
    } else if (!extFilter || extFilter.some((e) => name.endsWith(e))) {
      out.push({ name, path: full.replace(`${REPO_ROOT}/`, ''), size: st.size, mtime: st.mtime.toISOString() });
    }
  }
  return out;
}

function readJsonSafe(filePath) {
  try {
    return JSON.parse(readFileSync(filePath, 'utf-8'));
  } catch {
    return null;
  }
}

function detectFactoryId() {
  const bp = join(REPO_ROOT, 'docs', 'spec', 'factory-blueprint.yaml');
  if (!existsSync(bp)) return 'fabrica-agentica';
  const txt = readFileSync(bp, 'utf-8');
  const m = txt.match(/^factory_id:\s*(\S+)/m);
  return m ? m[1] : 'fabrica-agentica';
}

const FACTORY_ID = detectFactoryId();

function buildFactorySnapshot() {
  const graphPath = join(REPO_ROOT, 'delivery-graph', 'graph.json');
  const graph = readJsonSafe(graphPath) || { demands: [], requirements: [], tracks: [], nodes: [], gaps: [] };

  const intentwise = {
    drafts: listFiles(join(REPO_ROOT, '.intentwise', 'drafts'), ['.md']),
    ready: listFiles(join(REPO_ROOT, '.intentwise', 'ready'), ['.md']),
    active: listFiles(join(REPO_ROOT, '.intentwise', 'active'), ['.md']),
    completed: listFiles(join(REPO_ROOT, '.intentwise', 'completed'), ['.md']),
  };

  const eddContracts = listFilesRecursive(join(REPO_ROOT, 'contracts'), ['.yaml', '.yml', '.md', '.json']);
  const eddTasks = listFilesRecursive(join(REPO_ROOT, 'tasks'), ['.yaml', '.yml', '.md', '.json']);

  const whyloom = {
    initialized: existsSync(join(REPO_ROOT, 'whyloom.yaml')),
    indexed: existsSync(join(REPO_ROOT, '.whyloom', 'cache', 'graph.sqlite')),
    decisions: listFiles(join(REPO_ROOT, '.whyloom', 'decisions'), ['.md']),
    constraints: listFiles(join(REPO_ROOT, '.whyloom', 'constraints'), ['.md']),
  };

  const rawNotes = listFilesRecursive(join(REPO_ROOT, 'docs', 'raw_notes'), ['.md', '.txt']);
  let intakeInventory = null;
  const intakeScript = join(REPO_ROOT, 'scripts', 'intake-inventory.py');
  if (existsSync(intakeScript)) {
    try {
      const rawInv = execFileSync(resolvePythonBin(), ['scripts/intake-inventory.py', 'scan', '--repo-root', '.'], {
        cwd: REPO_ROOT,
        encoding: 'utf-8',
      });
      intakeInventory = JSON.parse(rawInv);
    } catch {
      intakeInventory = null;
    }
  }

  const archSnapshots = existsSync(ARCH_DIR)
    ? readdirSync(ARCH_DIR).filter((f) => !f.startsWith('.')).sort().reverse()
    : [];
  const archflowRoot = join(REPO_ROOT, 'architecture-diagram.html');
  let latestArchivedArchflow = '';
  for (const snap of archSnapshots) {
    const snapDir = join(ARCH_DIR, snap);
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
  const contracts = listFiles(join(REPO_ROOT, 'src', 'databricks_factory', 'contracts'), ['.yaml', '.yml']);
  const resources = listFiles(join(REPO_ROOT, 'resources'), ['.yaml', '.yml']);

  let recentCommits = [];
  try {
    const rawLog = execFileSync(
      'git',
      ['-C', REPO_ROOT, 'log', '-n', '10', '--pretty=format:%h|%ad|%s', '--date=short'],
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

  const latestWeeklyExec = join(WEEKLY_DIR, 'latest-executive-slides.html');
  const latestWeeklyTech = join(WEEKLY_DIR, 'latest-technical-status.md');
  const weekly = {
    hasExecutive: existsSync(latestWeeklyExec),
    hasTechnical: existsSync(latestWeeklyTech),
    technicalMarkdown: existsSync(latestWeeklyTech) ? readFileSync(latestWeeklyTech, 'utf-8') : '',
    weeks: existsSync(WEEKLY_DIR)
      ? readdirSync(WEEKLY_DIR).filter((f) => /^\d{4}-W\d{2}$/.test(f)).sort().reverse()
      : [],
  };

  const embeds = {
    dgeViewer: existsSync(join(REPO_ROOT, 'delivery-graph', 'view', 'index.html')),
    whyloomMap: existsSync(join(REPO_ROOT, 'docs', 'architecture', 'latest-whyloom-map.html')) ||
      existsSync(join(REPO_ROOT, 'docs', 'architecture', 'initial-whyloom-map.html')),
    archflow: existsSync(archflowRoot) || Boolean(latestArchivedArchflow),
    weeklyExec: existsSync(latestWeeklyExec),
  };

  return {
    ok: true,
    generatedAt: new Date().toISOString(),
    factoryId: FACTORY_ID,
    frameworkLabel: FACTORY_ID.includes('edd') ? 'EDD-Converge + Task-Spec (Databricks)' : 'DGE-IF (Databricks)',
    graph,
    intentwise,
    edd: {
      hasTaskSpec: existsSync(join(REPO_ROOT, '.taskspec')) || existsSync(join(REPO_ROOT, 'bin', 'taskspec')),
      contracts: eddContracts,
      tasks: eddTasks,
    },
    whyloom,
    rawNotes,
    intakeInventory,
    adoSync,
    learnings,
    recentCommits,
    weekly,
    archflowGuard: {
      hasUnarchivedRoot: existsSync(archflowRoot),
      status: existsSync(archflowRoot) ? 'NEEDS_VERSIONING' : 'CLEAN',
      snapshotsCount: archSnapshots.length,
    },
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

function normalizeHost(rawHost) {
  if (!rawHost) return '';
  return rawHost.startsWith('http://') || rawHost.startsWith('https://')
    ? rawHost.replace(/\/$/, '')
    : `https://${rawHost.replace(/\/$/, '')}`;
}

let cachedSpToken = { token: null, expiresAt: 0 };
async function resolveDatabricksToken(req) {
  const oboToken = req?.headers?.['x-forwarded-access-token'];
  if (oboToken && typeof oboToken === 'string') {
    return { token: oboToken, authMode: 'obo-user' };
  }
  if (process.env.DATABRICKS_TOKEN) {
    return { token: process.env.DATABRICKS_TOKEN, authMode: 'pat-env' };
  }
  const clientId = process.env.DATABRICKS_CLIENT_ID;
  const clientSecret = process.env.DATABRICKS_CLIENT_SECRET;
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  if (clientId && clientSecret && host) {
    if (cachedSpToken.token && Date.now() < cachedSpToken.expiresAt - 60_000) {
      return { token: cachedSpToken.token, authMode: 'sp-oauth-m2m' };
    }
    const basic = Buffer.from(`${clientId}:${clientSecret}`).toString('base64');
    const resp = await fetch(`${host}/oidc/v1/token`, {
      method: 'POST',
      headers: { Authorization: `Basic ${basic}`, 'Content-Type': 'application/x-www-form-urlencoded' },
      body: 'grant_type=client_credentials&scope=all-apis',
    });
    if (!resp.ok) throw new Error(`OAuth M2M token exchange failed (${resp.status})`);
    const payload = await resp.json();
    cachedSpToken = { token: payload.access_token, expiresAt: Date.now() + Number(payload.expires_in || 3600) * 1000 };
    return { token: cachedSpToken.token, authMode: 'sp-oauth-m2m' };
  }
  return { token: null, authMode: null };
}

async function resolveSpOrUserToken(req) {
  // Para Databricks Files API em UC Volume com recurso declarado no app, preferimos SP OAuth M2M (sempre tem WRITE_VOLUME via uc_securable) e fallback p/ OBO/PAT
  const clientId = process.env.DATABRICKS_CLIENT_ID;
  const clientSecret = process.env.DATABRICKS_CLIENT_SECRET;
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  if (clientId && clientSecret && host) {
    try {
      if (cachedSpToken.token && Date.now() < cachedSpToken.expiresAt - 60_000) {
        return { token: cachedSpToken.token, authMode: 'sp-oauth-m2m' };
      }
      const basic = Buffer.from(`${clientId}:${clientSecret}`).toString('base64');
      const resp = await fetch(`${host}/oidc/v1/token`, {
        method: 'POST',
        headers: { Authorization: `Basic ${basic}`, 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'grant_type=client_credentials&scope=all-apis',
      });
      if (resp.ok) {
        const payload = await resp.json();
        cachedSpToken = { token: payload.access_token, expiresAt: Date.now() + Number(payload.expires_in || 3600) * 1000 };
        return { token: cachedSpToken.token, authMode: 'sp-oauth-m2m' };
      }
    } catch {}
  }
  return resolveDatabricksToken(req);
}

async function ucVolumePutFile(req, relPath, contentStr) {
  if (!USE_UC_FILES_API) return { synced: false, reason: 'local-mode' };
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  const { token, authMode } = await resolveSpOrUserToken(req);
  if (!host || !token) return { synced: false, reason: 'no-token' };
  const cleanRel = relPath.replace(/^\/+/, '');
  const fullVolPath = `${UC_VOLUME_STATE_BASE}/${cleanRel}`;
  const resp = await fetch(`${host}/api/2.0/fs/files${fullVolPath}?overwrite=true`, {
    method: 'PUT',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/octet-stream' },
    body: Buffer.from(contentStr, 'utf-8'),
  });
  if (!resp.ok) {
    const errTxt = await resp.text().catch(() => '');
    return { synced: false, status: resp.status, error: errTxt.slice(0, 200), path: fullVolPath, authMode };
  }
  return { synced: true, path: fullVolPath, authMode };
}

async function ucVolumeGetFile(req, relPath) {
  if (!USE_UC_FILES_API) return null;
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  const { token } = await resolveSpOrUserToken(req);
  if (!host || !token) return null;
  const cleanRel = relPath.replace(/^\/+/, '');
  const fullVolPath = `${UC_VOLUME_STATE_BASE}/${cleanRel}`;
  try {
    const resp = await fetch(`${host}/api/2.0/fs/files${fullVolPath}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!resp.ok) return null;
    return await resp.text();
  } catch {
    return null;
  }
}

async function ucVolumeListRecursive(req, relDir, extFilter, out = []) {
  if (!USE_UC_FILES_API) return out;
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  const { token } = await resolveSpOrUserToken(req);
  if (!host || !token) return out;
  const cleanRel = relDir.replace(/^\/+|\/+$/g, '');
  const fullVolPath = `${UC_VOLUME_STATE_BASE}/${cleanRel}`;
  try {
    const resp = await fetch(`${host}/api/2.0/fs/directories${fullVolPath}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!resp.ok) return out;
    const payload = await resp.json();
    for (const item of payload.contents || []) {
      const name = item.name || String(item.path || '').split('/').pop() || '';
      if (!name || name.startsWith('.')) continue;
      const itemRel = `${cleanRel}/${name}`;
      if (item.is_directory) {
        await ucVolumeListRecursive(req, itemRel, extFilter, out);
      } else if (!extFilter || extFilter.some((e) => name.endsWith(e))) {
        out.push({
          name,
          path: itemRel,
          size: Number(item.file_size || 0),
          mtime: item.last_modified ? new Date(Number(item.last_modified)).toISOString() : new Date().toISOString(),
          source: 'uc-volume',
        });
      }
    }
  } catch {}
  return out;
}

export function buildCountrySql(country, year, dateStart = '', dateEnd = '') {
  const where = [];
  if (country && country !== 'ALL') where.push(`\`Country Code\` = '${country}'`);
  if (year && year !== 'ALL') where.push(`\`Order Year\` = ${Number(year)}`);
  if (dateStart) where.push(`\`Order Date\` >= DATE '${dateStart}'`);
  if (dateEnd) where.push(`\`Order Date\` <= DATE '${dateEnd}'`);
  const whereSql = where.length ? `\nWHERE ${where.join(' AND ')}` : '';
  return `SELECT
  \`Country Code\`,
  MEASURE(\`Gross Revenue\`) AS gross_revenue,
  MEASURE(\`Net Revenue\`) AS net_revenue,
  MEASURE(\`Completed Orders\`) AS completed_orders,
  MEASURE(\`Average Ticket\`) AS average_ticket,
  MEASURE(\`Net Margin %\`) AS net_margin_pct,
  MEASURE(\`Gross Revenue (BRL)\`) AS gross_revenue_brl,
  MEASURE(\`Net Revenue (BRL)\`) AS net_revenue_brl
FROM ${METRIC_DEF.source}${whereSql}
GROUP BY ALL
ORDER BY net_revenue DESC`;
}

export function buildYearBoundsSql(country, dateStart = '', dateEnd = '') {
  const where = [];
  if (country && country !== 'ALL') where.push(`\`Country Code\` = '${country}'`);
  if (dateStart) where.push(`\`Order Date\` >= DATE '${dateStart}'`);
  if (dateEnd) where.push(`\`Order Date\` <= DATE '${dateEnd}'`);
  const whereSql = where.length ? `\nWHERE ${where.join(' AND ')}` : '';
  return `SELECT
  MIN(\`Order Year\`) AS min_year,
  MAX(\`Order Year\`) AS max_year
FROM ${METRIC_DEF.source}${whereSql}`;
}

export function buildYtdSql(country, targetYear, dateStart = '', dateEnd = '') {
  const yr = Number(targetYear);
  const where = [`\`Order Year\` = ${yr}`];
  if (country && country !== 'ALL') where.push(`\`Country Code\` = '${country}'`);
  if (dateStart) where.push(`\`Order Date\` >= DATE '${dateStart}'`);
  if (dateEnd) where.push(`\`Order Date\` <= DATE '${dateEnd}'`);
  return `SELECT
  \`Order Date\`,
  MEASURE(\`Net Revenue YTD\`) AS net_revenue_ytd
FROM ${METRIC_DEF.source}
WHERE ${where.join(' AND ')}
GROUP BY ALL
ORDER BY \`Order Date\` DESC
LIMIT 1`;
}

export function formatPeriodLabel(year, minYear, maxYear, dateStart = '', dateEnd = '') {
  if (dateStart || dateEnd) {
    const ytdSuffix = maxYear ? ` • YTD ${maxYear}` : '';
    return `Período ${dateStart || '...'} a ${dateEnd || '...'}${ytdSuffix}`;
  }
  if (year !== 'ALL') return `Ano ${year}`;
  if (minYear && maxYear && minYear !== maxYear) return `${minYear}–${maxYear} (Todos os Anos • YTD ${maxYear})`;
  if (maxYear) return `Ano ${maxYear} (Todos os Anos • YTD ${maxYear})`;
  return 'Todos os Anos';
}

async function runDatabricksSql(host, warehouseId, token, statement) {
  const resp = await fetch(`${host}/api/2.0/sql/statements`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ warehouse_id: warehouseId, statement, wait_timeout: '30s', on_wait_timeout: 'CONTINUE' }),
  });
  if (!resp.ok) throw new Error(`SQL Statements API error (${resp.status})`);
  const data = await resp.json();
  if (data?.status?.state !== 'SUCCEEDED') {
    throw new Error(`SQL state=${data?.status?.state}: ${data?.status?.error?.message || 'unknown'}`);
  }
  return data?.result?.data_array || [];
}

export function loadLatestParityProof() {
  const proofPath = process.env.PARITY_PROOF_PATH || join(REPO_ROOT, 'docs', 'GENIE-PARITY-PROOF.json');
  const maxAgeDays = Number(process.env.PARITY_PROOF_MAX_AGE_DAYS || 7);
  if (!existsSync(proofPath)) return null;
  try {
    const p = JSON.parse(readFileSync(proofPath, 'utf-8'));
    if (!p || typeof p !== 'object') return null;
    const validatedAt = p.validated_at || null;
    let ageDays = null;
    let status = 'VALID';
    let expired = false;
    if (!validatedAt) {
      status = 'MISSING_TIMESTAMP';
      expired = true;
    } else {
      const ts = Date.parse(String(validatedAt));
      if (!Number.isFinite(ts)) {
        status = 'INVALID_TIMESTAMP';
        expired = true;
      } else {
        ageDays = Number(((Date.now() - ts) / 86400000).toFixed(4));
        if (ageDays < 0) {
          status = 'FUTURE_TIMESTAMP';
        } else if (ageDays > maxAgeDays) {
          status = 'EXPIRED';
          expired = true;
        }
      }
    }
    if (status === 'VALID' && p.ok !== true) {
      status = 'FAILED';
    }
    const passed = status === 'VALID' && p.ok === true;
    return {
      passed,
      status,
      expired,
      ageDays,
      maxAgeDays,
      datasetScope: 'live-proof-snapshot',
      validatedAt,
      maxDiffPct: p.genie_max_diff_pct ?? p.max_diff_pct ?? null,
      localComparisons: p.local_four_way_comparisons ?? null,
      liveComparisons: p.live_genie_comparisons ?? p.genie_comparisons_count ?? null,
      source: proofPath.startsWith(REPO_ROOT) ? proofPath.replace(`${REPO_ROOT}/`, '') : proofPath,
    };
  } catch {
    return null;
  }
}

async function queryLiveMetricView(req, country, year, dateStart = '', dateEnd = '') {
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  const warehouseId = process.env.DATABRICKS_WAREHOUSE_ID;
  if (!host || !warehouseId) return null;
  const { token, authMode } = await resolveDatabricksToken(req);
  if (!token) return null;

  const countrySql = buildCountrySql(country, year, dateStart, dateEnd);
  let countryRows;
  let ytdRows = [];
  let minYear = null;
  let maxYear = null;
  let targetYear = year === 'ALL' ? null : Number(year);

  if (year === 'ALL') {
    const boundsSql = buildYearBoundsSql(country, dateStart, dateEnd);
    const [cRows, bRows] = await Promise.all([
      runDatabricksSql(host, warehouseId, token, countrySql),
      runDatabricksSql(host, warehouseId, token, boundsSql),
    ]);
    countryRows = cRows;
    if (bRows.length && bRows[0][1] != null && bRows[0][1] !== '') {
      minYear = bRows[0][0] != null && bRows[0][0] !== '' ? Number(bRows[0][0]) : null;
      maxYear = Number(bRows[0][1]);
      targetYear = maxYear;
      ytdRows = await runDatabricksSql(host, warehouseId, token, buildYtdSql(country, targetYear, dateStart, dateEnd));
    }
  } else {
    minYear = targetYear;
    maxYear = targetYear;
    [countryRows, ytdRows] = await Promise.all([
      runDatabricksSql(host, warehouseId, token, countrySql),
      runDatabricksSql(host, warehouseId, token, buildYtdSql(country, targetYear, dateStart, dateEnd)),
    ]);
  }

  const rawByCountry = countryRows.map((row) => ({
    country: String(row[0]),
    gross: Number(row[1] || 0),
    net: Number(row[2] || 0),
    orders: Number(row[3] || 0),
    avgTicket: Number(row[4] || 0),
    marginPct: Number(row[5] || 0),
    grossBrl: row[6] != null ? Number(row[6]) : undefined,
    netBrl: row[7] != null ? Number(row[7]) : undefined,
  }));
  const ytdSingle = ytdRows.length ? Number(ytdRows[0][1] || 0) : 0;
  const agg = buildCurrencyAggregation(rawByCountry, null, ytdSingle, { demoMode: false });

  return {
    metricKey: 'orders_executive',
    source: METRIC_DEF.source,
    executor: authMode === 'obo-user' ? 'user' : authMode,
    mode: `databricks-sql-warehouse (${authMode})`,
    demoMode: false,
    demoNotice: null,
    freshness: new Date().toISOString(),
    ytdYear: targetYear,
    periodLabel: formatPeriodLabel(year, minYear, maxYear, dateStart, dateEnd),
    rowCount: agg.byCountry.length,
    mixedCurrencies: agg.mixedCurrencies,
    currenciesPresent: agg.currenciesPresent,
    currencyNotice: agg.currencyNotice,
    consolidatedBrl: agg.consolidatedBrl,
    consolidatedBrlReason: agg.consolidatedBrlReason,
    summary: agg.summary,
    byCurrency: agg.byCurrency,
    byCountry: agg.byCountry,
    generatedSql: `${countrySql};`,
    parity: loadLatestParityProof(),
  };
}

export function queryLocalParityMetricView(country, year, fallbackReason = null, dateStart = '', dateEnd = '', sourceRows = GOLD_ROWS) {
  const filtered = sourceRows.filter(
    (r) =>
      (country === 'ALL' || r.country_code === country) &&
      (year === 'ALL' || String(r.order_year) === String(year)) &&
      (!dateStart || r.order_date >= dateStart) &&
      (!dateEnd || r.order_date <= dateEnd)
  );
  const yearsPresent = filtered.map((r) => Number(r.order_year)).filter(Number.isFinite);
  const minYear = yearsPresent.length ? Math.min(...yearsPresent) : null;
  const maxYear = yearsPresent.length ? Math.max(...yearsPresent) : null;
  const targetYear = year === 'ALL' ? maxYear : Number(year);

  const byMap = new Map();
  const ytdByCountry = {};
  for (const r of filtered) {
    const cur = byMap.get(r.country_code) || {
      country: r.country_code,
      currency: r.currency_code || COUNTRY_CURRENCY[r.country_code] || r.country_code,
      gross: 0,
      net: 0,
      orders: 0,
    };
    cur.gross += r.gross_revenue;
    cur.net += r.net_revenue;
    cur.orders += r.completed_orders;
    byMap.set(r.country_code, cur);
    if (targetYear != null && Number(r.order_year) === targetYear) {
      ytdByCountry[r.country_code] = (ytdByCountry[r.country_code] || 0) + r.net_revenue;
    }
  }
  const rawByCountry = [...byMap.values()]
    .map((c) => ({ ...c, avgTicket: c.orders ? c.net / c.orders : 0, marginPct: c.gross ? c.net / c.gross : 0 }))
    .sort((a, b) => b.net - a.net);

  const agg = buildCurrencyAggregation(rawByCountry, ytdByCountry, 0, { demoMode: true });

  return {
    metricKey: 'orders_executive',
    source: METRIC_DEF.source,
    executor: METRIC_DEF.executor,
    mode: 'local-demo-parity-engine',
    demoMode: true,
    demoNotice: 'Modo Demonstração Local: exibindo dados sintéticos de exemplo (sem conexão Databricks configurada).',
    fallbackReason,
    freshness: new Date().toISOString(),
    ytdYear: targetYear,
    periodLabel: formatPeriodLabel(year, minYear, maxYear, dateStart, dateEnd),
    filterContext: { dateStart: dateStart || 'ALL', dateEnd: dateEnd || 'ALL' },
    rowCount: filtered.length,
    mixedCurrencies: agg.mixedCurrencies,
    currenciesPresent: agg.currenciesPresent,
    currencyNotice: agg.currencyNotice,
    consolidatedBrl: agg.consolidatedBrl,
    consolidatedBrlReason: agg.consolidatedBrlReason,
    summary: agg.summary,
    byCurrency: agg.byCurrency,
    byCountry: agg.byCountry,
    generatedSql: `${buildCountrySql(country, year, dateStart, dateEnd)};`,
    parity: loadLatestParityProof(),
  };
}

export function detectActionCapabilities(repoRoot = REPO_ROOT) {
  const hasFile = (...parts) => existsSync(join(repoRoot, ...parts));
  const hasDge = hasFile('node_modules', '.bin', 'dge');
  const hasWhyloom = hasFile('.venv', 'bin', 'whyloom');
  const hasPytest = hasFile('tests') && hasFile('.venv', 'bin', 'pytest');
  const hasCompound = hasFile('scripts', 'compound-and-refresh.sh') && hasDge;
  const hasOnboard = hasFile('scripts', 'onboard-existing.sh') && hasWhyloom;
  const hasArchArchive = hasFile('scripts', 'archive-delivery.sh');
  const hasSecrets = hasFile('.github', 'hooks', 'secrets-scanner', 'scan-secrets.sh');

  const dgeReason = hasDge
    ? null
    : "Indisponível no container Databricks Apps: requer CLI local 'dge' (node_modules/.bin/dge). Execute localmente ou no CI.";
  const wlReason = hasWhyloom
    ? null
    : "Indisponível no container Databricks Apps: requer CLI local 'whyloom' (.venv/bin/whyloom). Execute localmente.";
  const pytestReason = hasPytest
    ? null
    : 'Indisponível no container Databricks Apps: requer pasta tests/ e pytest (.venv/bin/pytest). Execute localmente ou no CI.';

  const pyCap = (relScript) => {
    const ok = hasFile(...relScript.split('/'));
    return {
      available: ok,
      cloudCompatible: true,
      reason: ok ? null : `Script ${relScript} não encontrado neste pacote.`,
    };
  };

  return {
    'intake-scan': pyCap('scripts/intake-inventory.py'),
    'intake-mark': pyCap('scripts/intake-inventory.py'),
    'onboard-brownfield': {
      available: hasOnboard,
      cloudCompatible: false,
      reason: hasOnboard ? null : 'Indisponível na nuvem: requer scripts/onboard-existing.sh e Whyloom local.',
    },
    'whyloom-context': { available: hasWhyloom, cloudCompatible: false, reason: wlReason },
    'whyloom-impact': { available: hasWhyloom, cloudCompatible: false, reason: wlReason },
    'whyloom-map': { available: hasWhyloom, cloudCompatible: false, reason: wlReason },
    'dge-validate': { available: hasDge, cloudCompatible: false, reason: dgeReason },
    'dge-status': { available: hasDge, cloudCompatible: false, reason: dgeReason },
    'ado-sync': { available: hasDge, cloudCompatible: false, reason: dgeReason },
    'archflow-guard': pyCap('scripts/validate-archflow-versioning.py'),
    'archflow-archive': {
      available: hasArchArchive,
      cloudCompatible: false,
      reason: hasArchArchive ? null : 'Indisponível na nuvem: requer scripts/archive-delivery.sh no workspace Git local.',
    },
    'compound-refresh': {
      available: hasCompound,
      cloudCompatible: false,
      reason: hasCompound ? null : "Indisponível na nuvem: requer scripts/compound-and-refresh.sh e CLI 'dge' local.",
    },
    'weekly-generate': pyCap('scripts/generate-weekly-status.py'),
    'secrets-scan': {
      available: hasSecrets,
      cloudCompatible: false,
      reason: hasSecrets ? null : 'Indisponível na nuvem: scanner de segredos roda no Git local e no CI (gitleaks).',
    },
    'dq-gate': pyCap('src/databricks_factory/quality/dq_runner.py'),
    'finops-gate': pyCap('src/databricks_factory/finops/finops_gate.py'),
    'spec-validate': pyCap('scripts/validate-factory-spec.py'),
    pytest: { available: hasPytest, cloudCompatible: false, reason: pytestReason },
    'pbi-regression': pyCap('scripts/pbi-regression.py'),
    'pbi-gate': pyCap('scripts/pbi-tmdl-gate.py'),
    'pbi-parity': pyCap('src/databricks_factory/metrics/metric_parity.py'),
    'reconcile-4way': pyCap('scripts/bi-e2e-reconciliation.py'),
    'genie-parity-5way': pyCap('scripts/genie-parity-validator.py'),
    'genie-parity-live': pyCap('scripts/genie-parity-validator.py'),
    'sync-metrics': pyCap('scripts/bi-e2e-reconciliation.py'),
    'ontology-validate': pyCap('scripts/ontology-engine.py'),
    'pbi-assessment-loop': pyCap('scripts/pbi-assessment.py'),
  };
}

function runAction(action, param = '') {
  const py = resolvePythonBin();
  const wl = resolveWhyloomBin();
  const safeParam = String(param || '').slice(0, 200);
  const safeId = String(param || 'IW-001').replace(/[^A-Za-z0-9_-]/g, '') || 'IW-001';
  const safeDem = String(param || 'DEM-001').replace(/[^A-Za-z0-9_-]/g, '') || 'DEM-001';

  const capabilities = detectActionCapabilities(REPO_ROOT);
  if (capabilities[action] && !capabilities[action].available) {
    return Promise.resolve({
      ok: false,
      code: 501,
      error: 'CAPABILITY_UNAVAILABLE_IN_CLOUD',
      durationMs: 0,
      stdout: '',
      stderr: capabilities[action].reason || `Ação '${action}' indisponível neste ambiente.`,
    });
  }

  const reconcileArgs = ['scripts/bi-e2e-reconciliation.py', 'reconcile', '--repo-root', '.'];
  if (action === 'reconcile-4way' && safeParam && safeParam.includes('..')) {
    const [ds, de] = safeParam.split('..').map((s) => s.replace(/[^0-9-]/g, ''));
    if (ds) reconcileArgs.push('--date-start', ds);
    if (de) reconcileArgs.push('--date-end', de);
  }
  const extraRawDir = STATE_DIR !== REPO_ROOT ? join(STATE_DIR, 'docs', 'raw_notes') : null;
  const stateInventoryFile = extraRawDir ? join(extraRawDir, '.intake-inventory.json') : null;
  const intakeScanArgs = ['scripts/intake-inventory.py', 'delta-brief', '--repo-root', '.'];
  const intakeMarkArgs = ['scripts/intake-inventory.py', 'mark-processed', '--repo-root', '.', '--contract', safeId];
  if (extraRawDir && stateInventoryFile) {
    intakeScanArgs.push('--extra-dir', extraRawDir, '--inventory-file', stateInventoryFile, '--output', join(extraRawDir, '.intake-delta-brief.md'));
    intakeMarkArgs.push('--extra-dir', extraRawDir, '--inventory-file', stateInventoryFile);
  }

  const map = {
    // Core Agentic Factory (Intake, Brownfield, Graph, Archflow, ADO, Learning, Weekly)
    'intake-scan': [py, intakeScanArgs],
    'intake-mark': [py, intakeMarkArgs],
    'onboard-brownfield': ['bash', ['scripts/onboard-existing.sh']],
    'whyloom-context': [wl, ['context', safeParam || 'orders medallion revenue']],
    'whyloom-impact': [wl, ['impact', safeParam || 'src/databricks_factory/transformations/orders_medallion.py']],
    'whyloom-map': [wl, ['map', '--output', 'docs/architecture/latest-whyloom-map.html']],
    'dge-validate': ['npx', ['--no-install', 'dge', 'validate']],
    'dge-status': ['npx', ['--no-install', 'dge', 'status', '--save']],
    'ado-sync': ['npx', ['--no-install', 'dge', 'sync', 'ado', '--org', 'databricks-factory', '--project', FACTORY_ID, '--area', 'DataEngineering', '--iteration', 'Sprint-01']],
    'archflow-guard': [py, ['scripts/validate-archflow-versioning.py', '--repo-root', '.']],
    'archflow-archive': ['bash', ['scripts/archive-delivery.sh', safeDem, 'slides']],
    'compound-refresh': ['bash', ['scripts/compound-and-refresh.sh']],
    'weekly-generate': [py, ['scripts/generate-weekly-status.py', '--repo-root', '.', '--days', '7']],
    'secrets-scan': ['bash', ['.github/hooks/secrets-scanner/scan-secrets.sh']],

    // Databricks Engineering, FinOps, Quality & Proofs
    'dq-gate': [py, ['src/databricks_factory/quality/dq_runner.py', '--contract', 'src/databricks_factory/contracts/orders_contract.yaml']],
    'finops-gate': [py, ['src/databricks_factory/finops/finops_gate.py', '--repo-root', '.', '--budget', 'src/databricks_factory/contracts/finops_budget.yaml']],
    'spec-validate': [py, ['scripts/validate-factory-spec.py']],
    'pytest': [py, ['-m', 'pytest', '-q']],

    // Power BI Modernization, Ontology & 4-Way Reconciliation
    'pbi-regression': [py, ['scripts/pbi-regression.py', 'run-suite', '--project-dir', 'bi/orders_executive']],
    'pbi-gate': [py, ['scripts/pbi-tmdl-gate.py', '--project-dir', 'bi/orders_executive_rebuilt', '--strict']],
    'pbi-parity': [py, ['src/databricks_factory/metrics/metric_parity.py', '--repo-root', '.']],
    'reconcile-4way': [py, reconcileArgs],
    'genie-parity-5way': [py, ['scripts/genie-parity-validator.py', '--repo-root', '.']],
    'genie-parity-live': [py, ['scripts/genie-parity-validator.py', '--repo-root', '.', '--live']],
    'sync-metrics': [py, ['scripts/bi-e2e-reconciliation.py', 'sync-metrics', '--repo-root', '.']],
    'ontology-validate': [py, ['scripts/ontology-engine.py', 'validate', '--repo-root', '.']],
    'pbi-assessment-loop': [py, ['scripts/pbi-assessment.py', 'demo-closed-loop', '--repo-root', '.']],
  };

  if (!map[action]) {
    return Promise.resolve({ ok: false, code: 400, durationMs: 0, stdout: '', stderr: `Ação não permitida: ${action}` });
  }
  const [bin, args] = map[action];
  return new Promise((res) => {
    const started = Date.now();
    const child = spawn(bin, args, { cwd: REPO_ROOT, env: { ...process.env, BRIEF_SPEC_HOME: '/tmp/brief-spec-portal' } });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (c) => { stdout += c.toString(); });
    child.stderr.on('data', (c) => { stderr += c.toString(); });
    child.on('error', (err) => res({ ok: false, code: -1, durationMs: Date.now() - started, stdout, stderr: String(err) }));
    child.on('close', (code) => res({ ok: code === 0, code, durationMs: Date.now() - started, stdout, stderr }));
  });
}

function readBodyBuffer(req, maxBytes = 25 * 1024 * 1024) {
  return new Promise((res, rej) => {
    const chunks = [];
    let total = 0;
    req.on('data', (c) => {
      total += c.length;
      if (total > maxBytes) {
        rej(new Error('Payload excede o limite de 25MB'));
        req.destroy();
        return;
      }
      chunks.push(c);
    });
    req.on('end', () => res(Buffer.concat(chunks)));
    req.on('error', rej);
  });
}

function sendJson(res, status, data) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(data));
}

function serveFile(res, filePath) {
  if (!existsSync(filePath) || statSync(filePath).isDirectory()) return false;
  res.writeHead(200, { 'Content-Type': MIME[extname(filePath)] || 'application/octet-stream' });
  res.end(readFileSync(filePath));
  return true;
}

// Plataforma Dual — evolução v5.6.1 -> v5.6.2 (Perfis de Compliance Autônomos)
export function resolveComplianceProfile(env = process.env) {
  const truthy = (v) => ['1', 'true', 'yes', 'on'].includes(String(v || '').trim().toLowerCase());
  const falsy = (v) => ['0', 'false', 'no', 'off'].includes(String(v || '').trim().toLowerCase());
  const valid = new Set(['standard', 'no-hooks', 'zero-trace']);
  const explicit = String(env?.FACTORY_COMPLIANCE_PROFILE || '').trim().toLowerCase();

  let selectedProfile = 'standard';
  let autoAdjusted = false;
  const reasons = [];

  if (explicit && explicit !== 'auto' && valid.has(explicit)) {
    selectedProfile = explicit;
    reasons.push(`Seleção explícita via FACTORY_COMPLIANCE_PROFILE=${explicit}.`);
  } else {
    const zeroReasons = [];
    if (falsy(env?.FACTORY_ALLOW_FILE_TRACE)) zeroReasons.push('FACTORY_ALLOW_FILE_TRACE=0');
    if (truthy(env?.FACTORY_PII_STRICT)) zeroReasons.push('FACTORY_PII_STRICT=1');
    if (truthy(env?.CORPORATE_DLP_MODE)) zeroReasons.push('CORPORATE_DLP_MODE=1');
    if (truthy(env?.FACTORY_EPHEMERAL_TRACE)) zeroReasons.push('FACTORY_EPHEMERAL_TRACE=1');

    const noHooksReasons = [];
    if (falsy(env?.FACTORY_ALLOW_HOOKS)) noHooksReasons.push('FACTORY_ALLOW_HOOKS=0');
    if (String(env?.FACTORY_RUNTIME || '').trim().toLowerCase() === 'databricks-apps' || Boolean(String(env?.DATABRICKS_APP_NAME || '').trim())) {
      noHooksReasons.push('runtime=databricks-apps');
    }
    if (String(env?.POWERSHELL_LANGUAGE_MODE || '').trim().toLowerCase() === 'constrainedlanguage') {
      noHooksReasons.push('PowerShell ConstrainedLanguage');
    }

    if (zeroReasons.length > 0) {
      selectedProfile = 'zero-trace';
      autoAdjusted = true;
      reasons.push(...zeroReasons);
    } else if (noHooksReasons.length > 0) {
      selectedProfile = 'no-hooks';
      autoAdjusted = true;
      reasons.push(...noHooksReasons);
    } else {
      selectedProfile = 'standard';
      reasons.push('Ambiente compatível com escrita e hooks; mantido Perfil 1 (standard).');
    }
  }

  return {
    startingProfile: 'standard',
    selectedProfile,
    autoAdjusted,
    skillsEnabled: true,
    hooksEnabled: selectedProfile === 'standard',
    fileTraceMode: selectedProfile === 'zero-trace' ? 'sanitized-metadata-only' : 'full',
    reasons,
  };
}

function getPortalStatus(req) {
  const userEmail = req?.headers?.['x-forwarded-email'] || (IS_DATABRICKS_APP ? 'databricks-sso-user' : 'local-developer');
  const complianceProfile = resolveComplianceProfile(process.env);
  const decks = [];
  if (existsSync(ARCH_DIR)) {
    for (const f of [
      '00-central-apresentacoes.html',
      '06-entregaveis-fluxo-agentico-personas.html',
      '05-visao-executiva-sem-codigo-modulos-e-fluxos.html',
      '04-modulos-conversas-comandos-e-resultados.html',
      '03-funcionamento-fabrica-agentica-databricks.html',
      '01-fluxo-entrega-dge-if.html',
      '02-fluxo-entrega-edd-converge.html',
      'pbi-rebuilt-fake-demo.html',
    ]) {
      if (existsSync(join(ARCH_DIR, f))) decks.push(f);
    }
  }
  return {
    ok: true,
    factoryId: FACTORY_ID,
    runtime: IS_DATABRICKS_APP ? 'databricks-apps' : 'localhost-or-docker',
    user: userEmail,
    metricViewSource: METRIC_DEF.source,
    warehouseConfigured: Boolean(process.env.DATABRICKS_WAREHOUSE_ID),
    hostConfigured: Boolean(process.env.DATABRICKS_HOST),
    routes: {
      portal: '/',
      biApp: '/bi/',
      demoPbiFake: '/demo-pbi',
      decks: decks.map((d) => `/apresentacoes/${d}`),
      weeklyExec: existsSync(join(WEEKLY_DIR, 'latest-executive-slides.html')) ? '/weekly-exec' : null,
      pbitStudioApi: '/api/pbit-studio/inspect',
      factorySnapshotApi: '/api/factory/snapshot',
    },
    dualMode: {
      localhostAndDocker: true,
      databricksAppsSingleSlot: true,
      privatePbitZeroGit: true,
      persistenceMode: PERSISTENCE_MODE,
      stateDir: STATE_DIR === REPO_ROOT ? 'workspace-local' : STATE_DIR,
    },
    complianceProfile,
    capabilities: detectActionCapabilities(REPO_ROOT),
  };
}

function shellQuote(val) {
  return `'${String(val).replace(/'/g, `'\\''`)}'`;
}

export function buildProposePrCommand(branch, title, changedFiles = [], versionLabel = 'v5.6.2') {
  const qBranch = shellQuote(branch);
  const qTitle = shellQuote(title);
  const qBody = shellQuote(`Gerado via Portal da Fábrica Agêntica (${versionLabel})`);
  const paths = [];
  const seen = new Set();
  for (const rawLine of changedFiles || []) {
    const line = String(rawLine || '').trimEnd();
    if (!line) continue;
    const payload = line.length > 3 && line[2] === ' ' ? line.slice(3).trim() : line.trim();
    const candidates = payload.includes(' -> ') ? payload.split(' -> ') : [payload];
    for (const c of candidates) {
      const cleaned = c.trim().replace(/^"(.*)"$/, '$1');
      if (cleaned && !seen.has(cleaned)) {
        seen.add(cleaned);
        paths.push(cleaned);
      }
    }
  }
  const addStep = paths.length > 0
    ? `git add -A -- ${paths.map((fp) => shellQuote(fp)).join(' ')}`
    : 'git status --short';
  return `git checkout -b ${qBranch} && ${addStep} && git commit -m ${qTitle} && git push -u origin ${qBranch} && gh pr create --title ${qTitle} --body ${qBody}`;
}

function isOriginAllowed(req) {
  const origin = req?.headers?.origin;
  if (!origin || typeof origin !== 'string') return true;
  try {
    const parsed = new URL(origin);
    const originHost = parsed.host.toLowerCase();
    const reqHost = String(req?.headers?.host || '').toLowerCase();
    if (reqHost && originHost === reqHost) return true;
    const fwdHost = String(req?.headers?.['x-forwarded-host'] || '').split(',')[0].trim().toLowerCase();
    if (IS_DATABRICKS_APP && fwdHost && originHost === fwdHost) return true;
    if (IS_DATABRICKS_APP && process.env.DATABRICKS_APP_URL) {
      try {
        if (originHost === new URL(process.env.DATABRICKS_APP_URL).host.toLowerCase()) return true;
      } catch {}
    }
    const localHosts = new Set([`127.0.0.1:${PORT}`, `localhost:${PORT}`]);
    if (!IS_DATABRICKS_APP && localHosts.has(originHost)) return true;
    return false;
  } catch {
    return false;
  }
}

function parseGroupList(raw) {
  return String(raw || '')
    .split(/[\s,;]+/)
    .map((g) => g.trim().toLowerCase())
    .filter(Boolean);
}

const PORTAL_ENFORCE_RBAC =
  process.env.PORTAL_ENFORCE_RBAC === '1' ||
  process.env.PORTAL_ENFORCE_RBAC === 'true' ||
  (IS_DATABRICKS_APP && process.env.PORTAL_ENFORCE_RBAC !== '0');

const PORTAL_EXECUTOR_GROUPS = new Set(
  parseGroupList(process.env.PORTAL_EXECUTOR_GROUPS || 'data-platform-engineers,data-platform-leads')
);
const PORTAL_APPROVER_GROUPS = new Set(
  parseGroupList(process.env.PORTAL_APPROVER_GROUPS || 'data-platform-leads,data-stewards')
);

// Política explícita default-deny para TODAS as rotas POST: qualquer rota nova sem regra é negada (403).
const POST_ROUTE_POLICY = Object.freeze({
  '/api/assessment/decisions': 'approver',
  '/api/assessment/apply': 'approver',
  '/api/portal/action': 'executor',
  '/api/factory/ado-link': 'executor',
  '/api/factory/raw-note': 'executor',
  '/api/factory/propose-pr': 'executor',
  '/api/pbi-universal/create': 'executor',
  '/api/pbi-universal/edit-preserve': 'executor',
  '/api/pbit-studio/add-kpi': 'executor',
  '/api/ontology/resolve': 'readonly',
  '/api/pbi-universal/extract-tmdl': 'readonly',
  '/api/pbi-universal/compare-ground-truth': 'readonly',
  '/api/pbi-universal/mirror-upload': 'readonly',
  '/api/pbi-universal/dax-probe': 'readonly',
  '/api/pbit-studio/inspect': 'readonly',
});

const scimIdentityCache = new Map();

async function resolveAuthenticatedIdentity(req) {
  // Nunca confiar em cabeçalhos de papel/grupo enviados pelo cliente (x-portal-role, x-portal-groups, x-forwarded-groups).
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  const oboToken = typeof req?.headers?.['x-forwarded-access-token'] === 'string'
    ? req.headers['x-forwarded-access-token'].trim()
    : '';
  if (!host || !oboToken) {
    return { authenticated: false, email: null, groups: [] };
  }

  const cacheKey = createHash('sha256').update(`${host}|${oboToken}`).digest('hex');
  const cached = scimIdentityCache.get(cacheKey);
  if (cached && cached.expiresAt > Date.now()) {
    return cached.value;
  }

  try {
    const resp = await fetch(`${host}/api/2.0/preview/scim/v2/Me`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${oboToken}`, Accept: 'application/json' },
    });
    if (!resp.ok) {
      return { authenticated: false, email: null, groups: [] };
    }
    const me = await resp.json();
    const groups = Array.isArray(me?.groups)
      ? me.groups
          .map((g) => String(g?.display || g?.value || '').trim().toLowerCase())
          .filter(Boolean)
      : [];
    const email = String(me?.userName || me?.emails?.[0]?.value || '').trim() || null;
    const value = { authenticated: true, email, groups };
    scimIdentityCache.set(cacheKey, { value, expiresAt: Date.now() + 60_000 });
    return value;
  } catch {
    return { authenticated: false, email: null, groups: [] };
  }
}

async function checkRbac(req, pathname) {
  if (!PORTAL_ENFORCE_RBAC) return { allowed: true, email: null };
  const tier = POST_ROUTE_POLICY[pathname];
  if (!tier) {
    return {
      allowed: false,
      error: 'RBAC_ROUTE_UNMAPPED',
      message: `Rota POST '${pathname}' sem política RBAC explícita (default-deny).`,
      requiredGroups: [],
      email: null,
    };
  }
  const identity = await resolveAuthenticatedIdentity(req);
  if (!identity.authenticated) {
    return {
      allowed: false,
      error: 'RBAC_FORBIDDEN',
      message: 'Identidade autenticada via SCIM/OBO obrigatória para requisições POST no Portal.',
      requiredGroups: tier === 'approver' ? [...PORTAL_APPROVER_GROUPS] : tier === 'executor' ? [...PORTAL_EXECUTOR_GROUPS] : [],
      email: null,
    };
  }
  if (tier === 'readonly') {
    return { allowed: true, email: identity.email, groups: identity.groups };
  }
  const required = tier === 'approver' ? PORTAL_APPROVER_GROUPS : PORTAL_EXECUTOR_GROUPS;
  const allowed = identity.groups.some((g) => required.has(g));
  return {
    allowed,
    error: allowed ? null : 'RBAC_FORBIDDEN',
    message: allowed ? null : 'Grupo autenticado sem permissão para executar ou aprovar esta operação no Portal.',
    requiredGroups: [...required],
    email: identity.email,
    groups: identity.groups,
  };
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url || '/', `http://127.0.0.1:${PORT}`);
  const p = url.pathname;

  if (req.method === 'POST' && !isOriginAllowed(req)) {
    return sendJson(res, 403, {
      ok: false,
      error: 'ORIGIN_FORBIDDEN',
      message: 'Origem HTTP não autorizada para requisições POST no Portal.',
      origin: req.headers.origin || null,
    });
  }

  let verifiedAuthEmail = null;
  if (req.method === 'POST') {
    const rbac = await checkRbac(req, p);
    verifiedAuthEmail = rbac.email || null;
    if (!rbac.allowed) {
      return sendJson(res, 403, {
        ok: false,
        error: rbac.error || 'RBAC_FORBIDDEN',
        message: rbac.message || 'Acesso negado pela política RBAC do Portal.',
        requiredGroups: rbac.requiredGroups || [],
      });
    }
  }

  if (req.method === 'GET' && p === '/api/health') {
    return sendJson(res, 200, {
      ok: true,
      app: 'factory-unified-portal',
      factoryId: FACTORY_ID,
      runtime: IS_DATABRICKS_APP ? 'databricks-apps' : 'localhost-or-docker',
      metricSource: METRIC_DEF.source,
    });
  }

  if (req.method === 'GET' && p === '/api/portal/status') {
    return sendJson(res, 200, getPortalStatus(req));
  }

  if (req.method === 'GET' && p === '/api/factory/snapshot') {
    const snap = buildFactorySnapshot();
    const byPath = new Map((snap.rawNotes || []).map((n) => [n.path, n]));
    if (STATE_DIR !== REPO_ROOT) {
      for (const localNote of listFilesRecursive(join(STATE_DIR, 'docs', 'raw_notes'), ['.md', '.txt'])) {
        const rel = localNote.path.replace(`${STATE_DIR}/`, '');
        if (!byPath.has(rel)) byPath.set(rel, { ...localNote, path: rel, source: 'state-dir' });
      }
    }
    const ucNotes = await ucVolumeListRecursive(req, 'docs/raw_notes', ['.md', '.txt']);
    for (const n of ucNotes) {
      byPath.set(n.path, n);
    }
    snap.rawNotes = [...byPath.values()].sort((a, b) => a.path.localeCompare(b.path));
    snap.ucVolumeHydratedNotes = ucNotes.length;
    snap.capabilities = detectActionCapabilities(REPO_ROOT);
    return sendJson(res, 200, snap);
  }

  if (req.method === 'POST' && p === '/api/factory/raw-note') {
    try {
      const raw = (await readBodyBuffer(req, 100_000)).toString('utf-8');
      const { slug, title, content, folder } = raw ? JSON.parse(raw) : {};
      const cleanSlug = String(slug || title || 'nova-demanda')
        .toLowerCase()
        .replace(/[^a-z0-9-]+/g, '-')
        .replace(/^-|-$/g, '') || 'nova-demanda';
      const cleanFolder = String(folder || '')
        .split('/')
        .map((seg) => seg.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^-|-$/g, ''))
        .filter(Boolean)
        .join('/');
      const dir = cleanFolder ? join(STATE_DIR, 'docs', 'raw_notes', cleanFolder) : join(STATE_DIR, 'docs', 'raw_notes');
      mkdirSync(dir, { recursive: true });
      const filePath = join(dir, `${cleanSlug}.md`);
      const mdContent = `# ${title || cleanSlug}\n\n${content || ''}\n`;
      writeFileSync(filePath, mdContent, 'utf-8');
      const relOut = cleanFolder ? `docs/raw_notes/${cleanFolder}/${cleanSlug}.md` : `docs/raw_notes/${cleanSlug}.md`;
      const ucSync = await ucVolumePutFile(req, relOut, mdContent);
      return sendJson(res, 201, { ok: true, path: relOut, persistenceMode: PERSISTENCE_MODE, ucVolumeSync: ucSync });
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    }
  }

  if (req.method === 'POST' && p === '/api/factory/ado-link') {
    try {
      const raw = (await readBodyBuffer(req, 50_000)).toString('utf-8');
      const { parentId, nodeId, adoTaskId, org, project } = raw ? JSON.parse(raw) : {};
      const adoScript = join(REPO_ROOT, 'scripts', 'ado-link-sync.py');
      if (!existsSync(adoScript)) {
        return sendJson(res, 200, {
          ok: true,
          stdout: `Vínculo registrado em modo simulado (${nodeId || 'DEM-001'} ↔ ADO #${adoTaskId || parentId || '1001'}).`,
          stderr: '',
        });
      }
      const py = resolvePythonBin();
      const args = ['scripts/ado-link-sync.py', '--repo-root', '.'];
      if (parentId) args.push('--parent-id', String(parentId).trim());
      if (org) args.push('--org', String(org).trim());
      if (project) args.push('--project', String(project).trim());
      if (nodeId && adoTaskId) args.push('--link', `${String(nodeId).trim()}=${String(adoTaskId).trim()}`);
      const out = await new Promise((resP) => {
        const started = Date.now();
        const child = spawn(py, args, { cwd: REPO_ROOT });
        let stdout = '';
        let stderr = '';
        child.stdout.on('data', (c) => { stdout += c.toString(); });
        child.stderr.on('data', (c) => { stderr += c.toString(); });
        child.on('close', (code) => resP({ ok: code === 0, code, durationMs: Date.now() - started, stdout, stderr }));
      });
      return sendJson(res, 200, out);
    } catch (err) {
      return sendJson(res, 400, { ok: false, stderr: String(err?.message || err) });
    }
  }

  if (req.method === 'POST' && p === '/api/portal/action') {
    try {
      const raw = (await readBodyBuffer(req, 100_000)).toString('utf-8');
      const { action, param } = raw ? JSON.parse(raw) : {};
      const out = await runAction(action, param);
      const status = out.code === 501 ? 501 : (out.code === 400 ? 400 : 200);
      return sendJson(res, status, out);
    } catch (err) {
      return sendJson(res, 400, { ok: false, stderr: String(err?.message || err) });
    }
  }

  if (req.method === 'GET' && p === '/api/ontology/summary') {
    try {
      const py = resolvePythonBin();
      const val = JSON.parse(execFileSync(py, ['scripts/ontology-engine.py', 'validate', '--repo-root', '.'], { cwd: REPO_ROOT, encoding: 'utf-8' }));
      const jldPath = join(REPO_ROOT, 'ontology', 'orders_ontology.jsonld');
      const jld = existsSync(jldPath) ? JSON.parse(readFileSync(jldPath, 'utf-8')) : {};
      const liveGeniePath = join(REPO_ROOT, 'ontology', 'genie_space_live.json');
      const liveGenie = existsSync(liveGeniePath) ? readJsonSafe(liveGeniePath) : null;
      return sendJson(res, 200, { ok: val.ok, readiness: val, entities: jld['dbx:entities'] || [], glossary: jld['dbx:businessGlossary'] || [], liveGenie });
    } catch (err) {
      return sendJson(res, 500, { ok: false, error: String(err?.message || err) });
    }
  }

  // Interactive Human-in-the-Loop Power BI Assessment Backlog & Portfolio Decisions
  if (req.method === 'GET' && p === '/api/assessment/backlog') {
    try {
      const py = resolvePythonBin();
      const planPath = join(REPO_ROOT, 'docs', 'POWERBI-ASSESSMENT-BACKLOG.yaml');
      const ucRemote = await ucVolumeGetFile(req, 'docs/POWERBI-ASSESSMENT-BACKLOG.yaml');
      if (ucRemote) {
        try { writeFileSync(planPath, ucRemote, 'utf-8'); } catch {}
      }
      if (!existsSync(planPath)) {
        execFileSync(py, ['scripts/pbi-assessment.py', 'assess', '--repo-root', '.', '--project-dir', 'bi/orders_executive_rebuilt', '--out-plan', 'docs/POWERBI-ASSESSMENT-BACKLOG.yaml', '--out-md', 'docs/POWERBI-ASSESSMENT-REPORT.md'], { cwd: REPO_ROOT, encoding: 'utf-8' });
      }
      const out = execFileSync(py, ['-c', 'import json, sys, yaml; print(json.dumps(yaml.safe_load(open(sys.argv[1], encoding="utf-8")), ensure_ascii=False))', planPath], { cwd: REPO_ROOT, encoding: 'utf-8' });
      return sendJson(res, 200, { ...JSON.parse(out), ucVolumeLoaded: Boolean(ucRemote) });
    } catch (err) {
      return sendJson(res, 500, { ok: false, error: String(err?.message || err) });
    }
  }

  if (req.method === 'POST' && p === '/api/assessment/decisions') {
    try {
      const raw = (await readBodyBuffer(req, 100_000)).toString('utf-8');
      const payload = raw ? JSON.parse(raw) : {};
      const py = resolvePythonBin();
      const repoPlanPath = join(REPO_ROOT, 'docs', 'POWERBI-ASSESSMENT-BACKLOG.yaml');
      const statePlanPath = join(STATE_DIR, 'docs', 'POWERBI-ASSESSMENT-BACKLOG.yaml');
      if (STATE_DIR !== REPO_ROOT) {
        mkdirSync(dirname(statePlanPath), { recursive: true });
        if (!existsSync(statePlanPath) && existsSync(repoPlanPath)) {
          writeFileSync(statePlanPath, readFileSync(repoPlanPath, 'utf-8'), 'utf-8');
        }
      }
      const planPath = STATE_DIR !== REPO_ROOT ? statePlanPath : repoPlanPath;
      const approvedBy = String(verifiedAuthEmail || req.headers['x-forwarded-email'] || (IS_DATABRICKS_APP ? 'databricks-sso-user' : 'local-developer')).slice(0, 160);
      const approvedAt = new Date().toISOString();
      const pyCode = `
import json, sys, yaml
plan_path = sys.argv[1]
payload = json.loads(sys.argv[2])
approved_by = sys.argv[3]
approved_at = sys.argv[4]
data = yaml.safe_load(open(plan_path, encoding="utf-8"))
port_map = {x["measure"]: x["decision"] for x in payload.get("portfolioDecisions", [])}
imp_map = {x["id"]: x["decision"] for x in payload.get("improvementDecisions", [])}
warnings = []
for row in data.get("kpi_portfolio", []):
    m = row.get("measure")
    if m in port_map:
        dec = port_map[m]
        if dec == "retire" and row.get("downstream_measures"):
            warnings.append(f"Protegido: {m} possui dependentes ({', '.join(row['downstream_measures'])}); mantido como keep.")
            row["decision"] = "keep"
        elif dec in ("keep", "optimize", "retire"):
            row["decision"] = dec
        row["approved_by"] = approved_by
        row["approved_at"] = approved_at
for imp in data.get("improvements", []):
    iid = imp.get("id")
    if iid in imp_map and imp_map[iid] in ("approved", "rejected", "pending"):
        imp["decision"] = imp_map[iid]
        imp["approved_by"] = approved_by
        imp["approved_at"] = approved_at
audit = {"approved_by": approved_by, "approved_at": approved_at}
data["last_decision_audit"] = audit
open(plan_path, "w", encoding="utf-8").write(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
print(json.dumps({"ok": True, "warnings": warnings, "audit": audit, "backlog": data}, ensure_ascii=False))
`;
      const out = execFileSync(py, ['-c', pyCode, planPath, JSON.stringify(payload), approvedBy, approvedAt], { cwd: REPO_ROOT, encoding: 'utf-8' });
      const parsedOut = JSON.parse(out);
      const ucSync = await ucVolumePutFile(req, 'docs/POWERBI-ASSESSMENT-BACKLOG.yaml', readFileSync(planPath, 'utf-8'));
      return sendJson(res, 200, { ...parsedOut, ucVolumeSync: ucSync });
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    }
  }

  if (req.method === 'POST' && p === '/api/assessment/apply') {
    try {
      const py = resolvePythonBin();
      const out = execFileSync(py, [
        'scripts/pbi-assessment.py', 'apply-approved',
        '--repo-root', '.',
        '--project-dir', 'bi/orders_executive_rebuilt',
        '--plan', 'docs/POWERBI-ASSESSMENT-BACKLOG.yaml',
      ], { cwd: REPO_ROOT, encoding: 'utf-8' });
      return sendJson(res, 200, JSON.parse(out));
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    }
  }

  if (req.method === 'GET' && p === '/user-playbook') {
    const pbPath = join(REPO_ROOT, 'docs', 'USER-PLAYBOOK.md');
    if (existsSync(pbPath)) {
      const md = readFileSync(pbPath, 'utf-8').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"/><title>Guia Rápido de Uso — Fábrica Agêntica</title><style>body{background:#070b14;color:#f1f5f9;font-family:-apple-system,Inter,sans-serif;max-width:920px;margin:32px auto;padding:0 24px;line-height:1.6}a{color:#38bdf8}pre{background:#10182b;border:1px solid #243554;padding:18px;border-radius:12px;white-space:pre-wrap;font-size:13.5px}</style></head><body><p><a href="/">← Voltar ao Portal</a></p><h1>📖 Guia Rápido de Uso (Dia a Dia)</h1><pre>${md}</pre></body></html>`);
      return;
    }
  }

  if (req.method === 'POST' && p === '/api/ontology/resolve') {
    try {
      const raw = (await readBodyBuffer(req, 50_000)).toString('utf-8');
      const { query } = raw ? JSON.parse(raw) : {};
      const py = resolvePythonBin();
      const out = execFileSync(py, ['scripts/ontology-engine.py', 'resolve', '--repo-root', '.', '--query', String(query || 'receita líquida por país').slice(0, 300)], {
        cwd: REPO_ROOT,
        encoding: 'utf-8',
      });
      return sendJson(res, 200, JSON.parse(out));
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    }
  }

  // Universal Power BI Engine (.pbix/.pbit -> TMDL, Create From Scratch, Layout-Lock, 4 Web Templates)
  if (req.method === 'GET' && p === '/api/pbi-universal/capabilities') {
    try {
      const py = resolvePythonBin();
      const out = execFileSync(py, ['scripts/pbi-universal-engine.py', 'capabilities'], { cwd: REPO_ROOT, encoding: 'utf-8' });
      return sendJson(res, 200, JSON.parse(out));
    } catch (err) {
      return sendJson(res, 500, { ok: false, error: String(err?.message || err) });
    }
  }

  if (req.method === 'POST' && p === '/api/pbi-universal/extract-tmdl') {
    const workDir = mkdtempSync(join(tmpdir(), 'pbi-univ-extract-'));
    try {
      const buf = await readBodyBuffer(req, 50 * 1024 * 1024);
      const rawName = (url.searchParams.get('filename') || 'uploaded.pbit').replace(/[^A-Za-z0-9_.-]/g, '_');
      const ext = rawName.toLowerCase().endsWith('.pbix') ? '.pbix' : '.pbit';
      const inPath = join(workDir, `input${ext}`);
      const outZip = join(workDir, 'extracted_pbip_tmdl.zip');
      writeFileSync(inPath, buf);
      const py = resolvePythonBin();
      const args = ['scripts/pbi-universal-engine.py', 'extract-tmdl', '--input', inPath, '--out-zip', outZip];
      if (url.searchParams.get('anonymize') === '1') args.push('--anonymize');
      const out = execFileSync(py, args, { cwd: REPO_ROOT, encoding: 'utf-8' });
      if (url.searchParams.get('download') === 'zip') {
        const zipBuf = readFileSync(outZip);
        res.writeHead(200, {
          'Content-Type': 'application/zip',
          'Content-Disposition': 'attachment; filename="powerbi_tmdl_pbip_extraido.zip"',
        });
        res.end(zipBuf);
        return;
      }
      return sendJson(res, 200, JSON.parse(out));
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    } finally {
      rmSync(workDir, { recursive: true, force: true });
    }
  }

  if (req.method === 'POST' && p === '/api/pbi-universal/create') {
    const workDir = mkdtempSync(join(tmpdir(), 'pbi-univ-create-'));
    try {
      const raw = (await readBodyBuffer(req, 100_000)).toString('utf-8');
      const spec = raw ? JSON.parse(raw) : {};
      const outDir = join(workDir, 'project');
      const outZip = join(workDir, 'created_pbip.zip');
      const outPbit = join(workDir, 'created_template.pbit');
      const py = resolvePythonBin();
      const out = execFileSync(
        py,
        ['scripts/pbi-universal-engine.py', 'create-from-scratch', '--spec-json', JSON.stringify(spec), '--out-dir', outDir, '--out-zip', outZip, '--out-pbit', outPbit],
        { cwd: REPO_ROOT, encoding: 'utf-8' }
      );
      const dl = url.searchParams.get('download');
      if (dl === 'pbit') {
        res.writeHead(200, { 'Content-Type': 'application/octet-stream', 'Content-Disposition': 'attachment; filename="powerbi_criado_via_codigo.pbit"' });
        res.end(readFileSync(outPbit));
        return;
      }
      if (dl === 'zip') {
        res.writeHead(200, { 'Content-Type': 'application/zip', 'Content-Disposition': 'attachment; filename="powerbi_criado_pbip_tmdl.zip"' });
        res.end(readFileSync(outZip));
        return;
      }
      return sendJson(res, 200, JSON.parse(out));
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    } finally {
      rmSync(workDir, { recursive: true, force: true });
    }
  }

  if (req.method === 'POST' && p === '/api/pbi-universal/edit-preserve') {
    const workDir = mkdtempSync(join(tmpdir(), 'pbi-univ-preserve-'));
    try {
      const raw = (await readBodyBuffer(req, 100_000)).toString('utf-8');
      const body = raw ? JSON.parse(raw) : {};
      const copyDir = join(workDir, 'orders_copy');
      const py = resolvePythonBin();
      const pyWrap = `
import json, shutil, subprocess, sys
from pathlib import Path
src = Path(sys.argv[1])
dst = Path(sys.argv[2])
shutil.copytree(src, dst)
r = subprocess.run([sys.executable, 'scripts/pbi-universal-engine.py', 'edit-preserve', '--project-dir', str(dst), '--name', sys.argv[3], '--expression', sys.argv[4], '--format-string', sys.argv[5]], capture_output=True, text=True)
if r.returncode != 0:
    print(json.dumps({"ok": False, "error": r.stderr or r.stdout}))
    sys.exit(0)
print(r.stdout)
`;
      const out = execFileSync(
        py,
        [
          '-c', pyWrap,
          join(REPO_ROOT, 'bi', 'orders_executive'),
          copyDir,
          String(body.name || 'Margem_Protegida_LayoutLock').slice(0, 64),
          String(body.expression || 'DIVIDE([Net Revenue], [Gross Revenue], 0)').slice(0, 240),
          String(body.formatString || '0.0%').slice(0, 32),
        ],
        { cwd: REPO_ROOT, encoding: 'utf-8' }
      );
      return sendJson(res, 200, JSON.parse(out));
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    } finally {
      rmSync(workDir, { recursive: true, force: true });
    }
  }

  if (req.method === 'POST' && p === '/api/factory/propose-pr') {
    try {
      const raw = (await readBodyBuffer(req, 50_000)).toString('utf-8');
      const body = raw ? JSON.parse(raw) : {};
      const title = String(body.title || 'feat(factory): aprovacao de backlog e evolucao governada').slice(0, 120);
      const branch = String(body.branch || `feat/factory-${new Date().toISOString().slice(0, 10)}`).replace(/[^a-zA-Z0-9/_-]/g, '-');
      let changedFiles = [];
      try {
        const st = execFileSync('git', ['-C', REPO_ROOT, 'status', '--short'], { encoding: 'utf-8' });
        changedFiles = st.trim().split('\n').filter(Boolean);
      } catch {}
      const ghPrCommand = buildProposePrCommand(branch, title, changedFiles, 'v5.6.2');
      return sendJson(res, 200, {
        ok: true,
        mode: 'safe-pr-proposal',
        branch,
        title,
        changedFilesCount: changedFiles.length,
        changedFiles,
        ghPrCommand,
        azureReposHint: 'No Azure DevOps Repos, abra PR da branch acima para main exigindo Build Validation (azure-pipelines.yml).',
      });
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    }
  }

  if (req.method === 'GET' && p === '/api/setup-windows.ps1') {
    const psPath = join(REPO_ROOT, 'scripts', 'setup-windows.ps1');
    if (existsSync(psPath)) {
      res.writeHead(200, {
        'Content-Type': 'text/plain; charset=utf-8',
        'Content-Disposition': 'attachment; filename="setup-windows.ps1"',
      });
      res.end(readFileSync(psPath));
      return;
    }
  }

  if (req.method === 'POST' && p === '/api/pbi-universal/compare-ground-truth') {
    const workDir = mkdtempSync(join(tmpdir(), 'pbi-cmp-gt-'));
    try {
      const raw = (await readBodyBuffer(req, 5 * 1024 * 1024)).toString('utf-8');
      const body = raw ? JSON.parse(raw) : {};
      const origin = body.origin || {};
      let target = body.target;
      if (!target) {
        // Se destino não foi passado manualmente, calcula automaticamente da Metric View local com país e período alvo informados
        const tCountry = String(body.targetCountry || 'ALL').replace(/[^A-Z]/g, '') || 'ALL';
        const tStart = String(body.targetDateStart ?? '');
        const tEnd = String(body.targetDateEnd ?? '');
        const mv = queryLocalParityMetricView(tCountry, 'ALL', null, tStart, tEnd);
        if (mv.mixedCurrencies) {
          return sendJson(res, 200, {
            ok: false,
            error_code: 'MIXED_CURRENCY_COMPARISON_BLOCKED',
            message: mv.currencyNotice,
            currenciesPresent: mv.currenciesPresent,
          });
        }
        const s = mv.summary || {};
        target = {
          source: 'databricks-metric-view',
          filter_context: { date_start: tStart || 'ALL', date_end: tEnd || 'ALL' },
          metrics: {
            'Gross Revenue': s.grossRevenue,
            'Net Revenue': s.netRevenue,
            'Completed Orders': s.completedOrders,
            'Average Ticket': Number((s.averageTicket || 0).toFixed(6)),
            'Net Margin %': Number((s.netMarginPct || 0).toFixed(6)),
          },
        };
      }
      const oPath = join(workDir, 'origin.json');
      const tPath = join(workDir, 'target.json');
      writeFileSync(oPath, JSON.stringify(origin, null, 2), 'utf-8');
      writeFileSync(tPath, JSON.stringify(target, null, 2), 'utf-8');
      const py = resolvePythonBin();
      const proc = spawn(py, ['scripts/pbi-dax-homologator.py', 'compare', '--origin', oPath, '--target', tPath], { cwd: REPO_ROOT });
      const out = await new Promise((resP) => {
        let stdout = '';
        let stderr = '';
        proc.stdout.on('data', (c) => { stdout += c.toString(); });
        proc.stderr.on('data', (c) => { stderr += c.toString(); });
        proc.on('close', () => {
          try { resP(JSON.parse(stdout)); } catch { resP({ ok: false, error: stderr || stdout }); }
        });
      });
      return sendJson(res, 200, out);
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    } finally {
      rmSync(workDir, { recursive: true, force: true });
    }
  }

  if (req.method === 'POST' && p === '/api/pbi-universal/mirror-upload') {
    const workDir = mkdtempSync(join(tmpdir(), 'pbi-mirror-'));
    try {
      const buf = await readBodyBuffer(req, 50 * 1024 * 1024);
      const rawName = (url.searchParams.get('filename') || 'uploaded.pbit').replace(/[^A-Za-z0-9_.-]/g, '_');
      const ext = rawName.toLowerCase().endsWith('.pbix') ? '.pbix' : '.pbit';
      const inPath = join(workDir, `input${ext}`);
      writeFileSync(inPath, buf);
      const py = resolvePythonBin();
      const out = JSON.parse(
        execFileSync(py, ['scripts/pbi-universal-engine.py', 'generate-template', '--style', 'mirror', '--format', 'html', '--title', rawName, '--source', inPath], {
          cwd: REPO_ROOT,
          encoding: 'utf-8',
        })
      );
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end(out.content);
      return;
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    } finally {
      rmSync(workDir, { recursive: true, force: true });
    }
  }

  if (req.method === 'POST' && p === '/api/pbi-universal/dax-probe') {
    try {
      const raw = (await readBodyBuffer(req, 50_000)).toString('utf-8');
      const body = raw ? JSON.parse(raw) : {};
      const py = resolvePythonBin();
      const args = [
        'scripts/pbi-dax-homologator.py', 'generate-probe',
        '--measures', String(body.measures || 'Net Revenue,Gross Revenue,Completed Orders,Net Margin %').slice(0, 300),
        '--date-table', String(body.dateTable || 'gold_orders_daily').slice(0, 80),
        '--date-column', String(body.dateColumn || 'order_date').slice(0, 80),
        '--date-start', String(body.dateStart || '2026-01-01').replace(/[^0-9-]/g, ''),
        '--date-end', String(body.dateEnd || '2026-11-11').replace(/[^0-9-]/g, ''),
      ];
      const out = JSON.parse(execFileSync(py, args, { cwd: REPO_ROOT, encoding: 'utf-8' }));
      if (url.searchParams.get('download') === 'ps1') {
        res.writeHead(200, {
          'Content-Type': 'text/plain; charset=utf-8',
          'Content-Disposition': 'attachment; filename="homologar_powerbi_windows_readonly.ps1"',
        });
        res.end(out.windows_powershell_script);
        return;
      }
      return sendJson(res, 200, out);
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    }
  }

  if (req.method === 'GET' && p === '/api/pbi-universal/template-preview') {
    try {
      const style = url.searchParams.get('style') || 'executive-clean';
      const fmt = url.searchParams.get('format') || 'html';
      const title = (url.searchParams.get('title') || 'Orders Executive BI').slice(0, 80);
      const py = resolvePythonBin();
      const out = JSON.parse(
        execFileSync(py, ['scripts/pbi-universal-engine.py', 'generate-template', '--style', style, '--format', fmt, '--title', title], {
          cwd: REPO_ROOT,
          encoding: 'utf-8',
        })
      );
      if (url.searchParams.get('download') === '1') {
        res.writeHead(200, {
          'Content-Type': fmt === 'react' ? 'text/plain; charset=utf-8' : 'text/html; charset=utf-8',
          'Content-Disposition': `attachment; filename="${out.filename}"`,
        });
        res.end(out.content);
        return;
      }
      if (fmt === 'html') {
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
        res.end(out.content);
        return;
      }
      return sendJson(res, 200, out);
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    }
  }

  // Private In-Memory .pbit Studio (ephemeral /tmp, zero Git persistence)
  if (req.method === 'POST' && (p === '/api/pbit-studio/inspect' || p === '/api/pbit-studio/add-kpi')) {
    const workDir = mkdtempSync(join(tmpdir(), 'pbit-portal-'));
    try {
      const buf = await readBodyBuffer(req);
      const inPath = join(workDir, 'uploaded.pbit');
      writeFileSync(inPath, buf);
      const py = resolvePythonBin();
      if (p === '/api/pbit-studio/inspect') {
        const out = execFileSync(py, ['scripts/pbi-pbit-studio.py', 'inspect', '--input', inPath, '--anonymize'], {
          cwd: REPO_ROOT,
          encoding: 'utf-8',
        });
        return sendJson(res, 200, JSON.parse(out));
      }
      const kpiName = (url.searchParams.get('name') || 'KPI_Portal_01').slice(0, 64);
      const kpiExpr = (url.searchParams.get('expr') || 'COUNTROWS(ALLSELECTED())').slice(0, 240);
      const kpiFmt = (url.searchParams.get('fmt') || '#,##0').slice(0, 32);
      const outPath = join(workDir, 'rebuilt.pbit');
      execFileSync(
        py,
        [
          'scripts/pbi-pbit-studio.py', 'add-kpi',
          '--input', inPath,
          '--output', outPath,
          '--name', kpiName,
          '--expression', kpiExpr,
          '--format-string', kpiFmt,
        ],
        { cwd: REPO_ROOT, encoding: 'utf-8' }
      );
      const rebuilt = readFileSync(outPath);
      res.writeHead(200, {
        'Content-Type': 'application/octet-stream',
        'Content-Disposition': 'attachment; filename="dashboard_alterado_via_codigo.pbit"',
      });
      res.end(rebuilt);
      return;
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err?.message || err) });
    } finally {
      rmSync(workDir, { recursive: true, force: true });
    }
  }

  // Live Databricks Metric View API (used by /bi/ and portal cards)
  if (req.method === 'GET' && p === '/api/metric-view/orders_executive') {
    const country = (url.searchParams.get('country') || 'ALL').replace(/[^A-Z]/g, '') || 'ALL';
    const year = (url.searchParams.get('year') || 'ALL').replace(/[^0-9A-Z]/g, '') || 'ALL';
    const dateStart = (url.searchParams.get('dateStart') || '').replace(/[^0-9-]/g, '');
    const dateEnd = (url.searchParams.get('dateEnd') || '').replace(/[^0-9-]/g, '');
    const databricksConfigured = Boolean(normalizeHost(process.env.DATABRICKS_HOST) && process.env.DATABRICKS_WAREHOUSE_ID);
    if (databricksConfigured) {
      try {
        const liveData = await queryLiveMetricView(req, country, year, dateStart, dateEnd);
        if (liveData) return sendJson(res, 200, liveData);
        return sendJson(res, 503, {
          ok: false,
          error: 'DATABRICKS_UNAVAILABLE',
          message: 'Databricks configurado, mas sem credencial/token válido para executar a consulta ao vivo.',
          source: METRIC_DEF.source,
          demoMode: false,
          summary: null,
          byCountry: [],
          parity: loadLatestParityProof(),
        });
      } catch (err) {
        return sendJson(res, 503, {
          ok: false,
          error: 'DATABRICKS_UNAVAILABLE',
          message: `Falha ao consultar Databricks SQL Warehouse: ${String(err?.message || err)}`,
          source: METRIC_DEF.source,
          demoMode: false,
          summary: null,
          byCountry: [],
          parity: loadLatestParityProof(),
        });
      }
    }
    const demoData = queryLocalParityMetricView(country, year, null, dateStart, dateEnd);
    return sendJson(res, 200, demoData);
  }

  // Interactive Embeds for Core Agentic Factory (Delivery-Graph, Whyloom Map, Archflow)
  if (req.method === 'GET' && p.startsWith('/embed/')) {
    const kind = p.replace('/embed/', '');
    let target = '';
    if (kind === 'dge-viewer') {
      target = join(REPO_ROOT, 'delivery-graph', 'view', 'index.html');
    } else if (kind === 'whyloom-map') {
      const latest = join(ARCH_DIR, 'latest-whyloom-map.html');
      const init = join(ARCH_DIR, 'initial-whyloom-map.html');
      target = existsSync(latest) ? latest : init;
    } else if (kind === 'archflow') {
      const rootArch = join(REPO_ROOT, 'architecture-diagram.html');
      if (existsSync(rootArch)) {
        target = rootArch;
      } else if (existsSync(ARCH_DIR)) {
        for (const snap of readdirSync(ARCH_DIR).filter((f) => !f.startsWith('.')).sort().reverse()) {
          const snapDir = join(ARCH_DIR, snap);
          if (existsSync(snapDir) && statSync(snapDir).isDirectory()) {
            const htmls = readdirSync(snapDir).filter((f) => f.endsWith('.html') && !f.includes('whyloom')).sort();
            if (htmls.length > 0) {
              target = join(snapDir, htmls[0]);
              break;
            }
          }
        }
      }
    }
    if (target && serveFile(res, target)) return;
    res.writeHead(404, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end('<div style="font-family:sans-serif;padding:24px;color:#e2e8f0;background:#070b14">Artefato ainda não gerado neste repositório.</div>');
    return;
  }

  // Portal Home
  if (req.method === 'GET' && (p === '/' || p === '/index.html')) {
    if (serveFile(res, join(PUBLIC_DIR, 'index.html'))) return;
  }

  // Demo Power BI Recriado (Dados Fakes)
  if (req.method === 'GET' && p === '/demo-pbi') {
    if (serveFile(res, join(ARCH_DIR, 'pbi-rebuilt-fake-demo.html'))) return;
    if (serveFile(res, join(PUBLIC_DIR, 'demo-pbi.html'))) return;
  }

  // Weekly Executive Slides
  if (req.method === 'GET' && p === '/weekly-exec') {
    if (serveFile(res, join(WEEKLY_DIR, 'latest-executive-slides.html'))) return;
  }

  // Apresentações / Decks estáticos
  if (req.method === 'GET' && p.startsWith('/apresentacoes/')) {
    const rel = p.replace('/apresentacoes/', '');
    const target = resolve(ARCH_DIR, rel);
    if (target.startsWith(ARCH_DIR) && serveFile(res, target)) return;
  }

  // Orders Executive BI App React bundle under /bi/
  if (req.method === 'GET' && (p === '/bi' || p.startsWith('/bi/'))) {
    const rel = p === '/bi' || p === '/bi/' ? 'index.html' : p.replace(/^\/bi\//, '');
    const cand = resolve(BI_DIST_DIR, rel);
    if (cand.startsWith(BI_DIST_DIR) && serveFile(res, cand)) return;
    if (serveFile(res, join(BI_DIST_DIR, 'index.html'))) return;
  }

  // Assets from BI app (/assets/*) if loaded inside iframe
  if (req.method === 'GET' && p.startsWith('/assets/')) {
    const rel = p.replace(/^\//, '');
    const biCand = resolve(BI_DIST_DIR, rel);
    if (biCand.startsWith(BI_DIST_DIR) && serveFile(res, biCand)) return;
    const ckCand = resolve(COCKPIT_DIST_DIR, rel);
    if (ckCand.startsWith(COCKPIT_DIST_DIR) && serveFile(res, ckCand)) return;
  }

  sendJson(res, 404, { error: 'Not found', path: p });
});

const IS_MAIN = Boolean(process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href);

if (IS_MAIN && process.argv.includes('--smoke')) {
  console.log(JSON.stringify({
    ok: true,
    portalStatus: getPortalStatus(null),
    factorySnapshot: {
      factoryId: FACTORY_ID,
      demands: buildFactorySnapshot().graph.demands.length,
      rawNotes: buildFactorySnapshot().rawNotes.length,
    },
    metricSample: queryLocalParityMetricView('BR', '2026', null, process.env.SMOKE_DATE_START || '', process.env.SMOKE_DATE_END || ''),
  }));
  process.exit(0);
}

if (IS_MAIN) {
  server.listen(PORT, HOST, () => {
    console.log(`Portal Unificado (${FACTORY_ID}) em http://${HOST}:${PORT} [runtime=${IS_DATABRICKS_APP ? 'databricks-apps' : 'local/docker'}]`);
  });
}
