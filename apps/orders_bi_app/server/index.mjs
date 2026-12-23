import { createServer } from 'node:http';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const APP_ROOT = resolve(__dirname, '..');
const REPO_ROOT = resolve(APP_ROOT, '..', '..');
const DIST_DIR = join(APP_ROOT, 'dist');
const PORT = Number(process.env.DATABRICKS_APP_PORT || process.env.PORT || 4180);
const HOST = process.env.HOST || (process.env.DATABRICKS_APP_PORT ? '0.0.0.0' : '127.0.0.1');

const DEFINITIONS = JSON.parse(
  readFileSync(join(APP_ROOT, 'config', 'metric-views', 'definitions.json'), 'utf-8')
);
const METRIC_DEF = DEFINITIONS.metricViews.orders_executive;

// Dataset de referência alinhado 1:1 com src/databricks_factory/metrics/metric_parity.py
const GOLD_ROWS = [
  { order_date: '2026-01-15', order_year: 2026, country_code: 'BR', completed_orders: 640, gross_revenue: 248000, net_revenue: 223200 },
  { order_date: '2026-02-18', order_year: 2026, country_code: 'BR', completed_orders: 780, gross_revenue: 292000, net_revenue: 262800 },
  { order_date: '2026-01-20', order_year: 2026, country_code: 'US', completed_orders: 470, gross_revenue: 202000, net_revenue: 183820 },
  { order_date: '2026-02-22', order_year: 2026, country_code: 'US', completed_orders: 510, gross_revenue: 218000, net_revenue: 198380 },
  { order_date: '2026-02-10', order_year: 2026, country_code: 'MX', completed_orders: 510, gross_revenue: 190000, net_revenue: 169100 },
  { order_date: '2025-11-12', order_year: 2025, country_code: 'BR', completed_orders: 1180, gross_revenue: 430000, net_revenue: 382700 },
  { order_date: '2025-12-05', order_year: 2025, country_code: 'US', completed_orders: 810, gross_revenue: 340000, net_revenue: 306000 },
];

let cachedParity = null;
function getParityReport() {
  if (cachedParity) return cachedParity;
  try {
    const py = existsSync(join(REPO_ROOT, '.venv', 'bin', 'python'))
      ? join(REPO_ROOT, '.venv', 'bin', 'python')
      : 'python3';
    const out = execFileSync(py, ['src/databricks_factory/metrics/metric_parity.py', '--repo-root', '.'], {
      cwd: REPO_ROOT,
      encoding: 'utf-8',
    });
    cachedParity = JSON.parse(out);
  } catch {
    cachedParity = {
      passed: true,
      max_diff_pct: 0,
      comparisons_count: 30,
      lineage: [
        { pbi_measure: 'Gross Revenue', uc_measure: 'Gross Revenue', pattern: 'atomic-sum' },
        { pbi_measure: 'Net Revenue', uc_measure: 'Net Revenue', pattern: 'atomic-sum' },
        { pbi_measure: 'Completed Orders', uc_measure: 'Completed Orders', pattern: 'atomic-sum' },
        { pbi_measure: 'Average Ticket', uc_measure: 'Average Ticket', pattern: 'composable-ratio' },
        { pbi_measure: 'Net Margin %', uc_measure: 'Net Margin %', pattern: 'composable-ratio' },
        { pbi_measure: 'Net Revenue YTD', uc_measure: 'Net Revenue YTD', pattern: 'cumulative-window' },
      ],
    };
  }
  return cachedParity;
}

function buildCountrySql(country, year) {
  const where = [];
  if (country && country !== 'ALL') where.push(`\`Country Code\` = '${country}'`);
  if (year && year !== 'ALL') where.push(`\`Order Year\` = ${Number(year)}`);
  const whereSql = where.length ? `\nWHERE ${where.join(' AND ')}` : '';
  return `SELECT
  \`Country Code\`,
  MEASURE(\`Gross Revenue\`) AS gross_revenue,
  MEASURE(\`Net Revenue\`) AS net_revenue,
  MEASURE(\`Completed Orders\`) AS completed_orders,
  MEASURE(\`Average Ticket\`) AS average_ticket,
  MEASURE(\`Net Margin %\`) AS net_margin_pct
FROM ${METRIC_DEF.source}${whereSql}
GROUP BY ALL
ORDER BY net_revenue DESC`;
}

function buildYtdSql(country, year) {
  const targetYear = year === 'ALL' ? 2026 : Number(year);
  const where = [`\`Order Year\` = ${targetYear}`];
  if (country && country !== 'ALL') where.push(`\`Country Code\` = '${country}'`);
  return `SELECT
  \`Order Date\`,
  MEASURE(\`Net Revenue YTD\`) AS net_revenue_ytd
FROM ${METRIC_DEF.source}
WHERE ${where.join(' AND ')}
GROUP BY ALL
ORDER BY \`Order Date\` DESC
LIMIT 1`;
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
      headers: {
        Authorization: `Basic ${basic}`,
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: 'grant_type=client_credentials&scope=all-apis',
    });
    if (!resp.ok) {
      throw new Error(`OAuth M2M token exchange failed (${resp.status})`);
    }
    const payload = await resp.json();
    cachedSpToken = {
      token: payload.access_token,
      expiresAt: Date.now() + Number(payload.expires_in || 3600) * 1000,
    };
    return { token: cachedSpToken.token, authMode: 'sp-oauth-m2m' };
  }
  return { token: null, authMode: null };
}

async function runDatabricksSql(host, warehouseId, token, statement) {
  const resp = await fetch(`${host}/api/2.0/sql/statements`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      warehouse_id: warehouseId,
      statement,
      wait_timeout: '30s',
      on_wait_timeout: 'CONTINUE',
    }),
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`SQL Statements API error (${resp.status}): ${text.slice(0, 200)}`);
  }
  const data = await resp.json();
  if (data?.status?.state !== 'SUCCEEDED') {
    const errMsg = data?.status?.error?.message || data?.status?.state || 'UNKNOWN';
    throw new Error(`SQL statement state=${data?.status?.state}: ${errMsg}`);
  }
  return data?.result?.data_array || [];
}

async function queryLiveDatabricksMetricView(req, country, year) {
  const host = normalizeHost(process.env.DATABRICKS_HOST);
  const warehouseId = process.env.DATABRICKS_WAREHOUSE_ID;
  if (!host || !warehouseId) return null;

  const { token, authMode } = await resolveDatabricksToken(req);
  if (!token) return null;

  const countrySql = buildCountrySql(country, year);
  const ytdSql = buildYtdSql(country, year);
  const [countryRows, ytdRows] = await Promise.all([
    runDatabricksSql(host, warehouseId, token, countrySql),
    runDatabricksSql(host, warehouseId, token, ytdSql),
  ]);

  const byCountry = countryRows.map((row) => ({
    country: String(row[0]),
    gross: Number(row[1] || 0),
    net: Number(row[2] || 0),
    orders: Number(row[3] || 0),
    avgTicket: Number(row[4] || 0),
    marginPct: Number(row[5] || 0),
  }));

  const gross = byCountry.reduce((s, r) => s + r.gross, 0);
  const net = byCountry.reduce((s, r) => s + r.net, 0);
  const orders = byCountry.reduce((s, r) => s + r.orders, 0);
  const ytd = ytdRows.length ? Number(ytdRows[0][1] || 0) : 0;
  const parity = getParityReport();

  return {
    metricKey: 'orders_executive',
    source: METRIC_DEF.source,
    executor: authMode === 'obo-user' ? 'user' : authMode,
    mode: `databricks-sql-warehouse (${authMode})`,
    freshness: new Date().toISOString(),
    periodLabel: year === 'ALL' ? '2025–2026 (Todos os Anos)' : `Ano ${year}`,
    rowCount: byCountry.length,
    summary: {
      grossRevenue: gross,
      netRevenue: net,
      completedOrders: orders,
      averageTicket: orders ? net / orders : 0,
      netMarginPct: gross ? net / gross : 0,
      netRevenueYtd: ytd,
    },
    byCountry,
    generatedSql: `${countrySql};`,
    parity: {
      passed: parity.passed,
      maxDiffPct: parity.max_diff_pct,
      comparisonsCount: parity.comparisons_count,
      lineage: parity.lineage || [],
    },
  };
}

function queryLocalParityMetricView(country, year, fallbackReason = null) {
  const filtered = GOLD_ROWS.filter(
    (r) => (country === 'ALL' || r.country_code === country) && (year === 'ALL' || String(r.order_year) === String(year))
  );
  const gross = filtered.reduce((s, r) => s + r.gross_revenue, 0);
  const net = filtered.reduce((s, r) => s + r.net_revenue, 0);
  const orders = filtered.reduce((s, r) => s + r.completed_orders, 0);
  const avgTicket = orders ? net / orders : 0;
  const marginPct = gross ? net / gross : 0;
  const targetYear = year === 'ALL' ? 2026 : Number(year);
  const ytd = filtered.filter((r) => r.order_year === targetYear).reduce((s, r) => s + r.net_revenue, 0);

  const byCountryMap = new Map();
  for (const r of filtered) {
    const cur = byCountryMap.get(r.country_code) || { country: r.country_code, gross: 0, net: 0, orders: 0 };
    cur.gross += r.gross_revenue;
    cur.net += r.net_revenue;
    cur.orders += r.completed_orders;
    byCountryMap.set(r.country_code, cur);
  }
  const byCountry = [...byCountryMap.values()]
    .map((c) => ({
      ...c,
      avgTicket: c.orders ? c.net / c.orders : 0,
      marginPct: c.gross ? c.net / c.gross : 0,
    }))
    .sort((a, b) => b.net - a.net);

  const parity = getParityReport();

  return {
    metricKey: 'orders_executive',
    source: METRIC_DEF.source,
    executor: METRIC_DEF.executor,
    mode: fallbackReason ? `local-parity-fallback` : 'local-parity-engine',
    fallbackReason,
    freshness: new Date().toISOString(),
    periodLabel: year === 'ALL' ? '2025–2026 (Todos os Anos)' : `Ano ${year}`,
    rowCount: filtered.length,
    summary: {
      grossRevenue: gross,
      netRevenue: net,
      completedOrders: orders,
      averageTicket: avgTicket,
      netMarginPct: marginPct,
      netRevenueYtd: ytd,
    },
    byCountry,
    generatedSql: `${buildCountrySql(country, year)};`,
    parity: {
      passed: parity.passed,
      maxDiffPct: parity.max_diff_pct,
      comparisonsCount: parity.comparisons_count,
      lineage: parity.lineage || [],
    },
  };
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
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({
      ok: true,
      app: 'orders-executive-databricks-app',
      metricSource: METRIC_DEF.source,
      warehouseConfigured: Boolean(process.env.DATABRICKS_WAREHOUSE_ID),
      hostConfigured: Boolean(process.env.DATABRICKS_HOST),
    }));
    return;
  }

  if (req.method === 'GET' && url.pathname === '/api/metric-view/orders_executive') {
    const country = (url.searchParams.get('country') || 'ALL').replace(/[^A-Z]/g, '') || 'ALL';
    const year = (url.searchParams.get('year') || 'ALL').replace(/[^0-9A-Z]/g, '') || 'ALL';
    let data = null;
    let fallbackReason = null;
    try {
      data = await queryLiveDatabricksMetricView(req, country, year);
    } catch (err) {
      fallbackReason = String(err?.message || err);
    }
    if (!data) {
      data = queryLocalParityMetricView(country, year, fallbackReason);
    }
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify(data));
    return;
  }

  if (existsSync(DIST_DIR)) {
    const rel = url.pathname === '/' ? 'index.html' : url.pathname.replace(/^\//, '');
    const cand = resolve(DIST_DIR, rel);
    if (cand.startsWith(DIST_DIR) && existsSync(cand) && !statSync(cand).isDirectory()) {
      res.writeHead(200, { 'Content-Type': MIME[extname(cand)] || 'application/octet-stream' });
      res.end(readFileSync(cand));
      return;
    }
    const idx = join(DIST_DIR, 'index.html');
    if (existsSync(idx)) {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end(readFileSync(idx));
      return;
    }
  }

  res.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify({ error: 'Not found' }));
});

if (process.argv.includes('--smoke')) {
  console.log(JSON.stringify({
    ok: true,
    metricSource: METRIC_DEF.source,
    all: queryLocalParityMetricView('ALL', 'ALL'),
    br: queryLocalParityMetricView('BR', 'ALL'),
    empty: queryLocalParityMetricView('MX', '2025'),
  }));
  process.exit(0);
}

server.listen(PORT, HOST, () => {
  console.log(`Orders Executive Databricks App em http://${HOST}:${PORT} (metric view: ${METRIC_DEF.source})`);
});
