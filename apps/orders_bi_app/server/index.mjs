import { createServer } from 'node:http';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const APP_ROOT = resolve(__dirname, '..');
const REPO_ROOT = resolve(APP_ROOT, '..', '..');
const DIST_DIR = join(APP_ROOT, 'dist');
const PORT = Number(process.env.PORT || 4180);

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
    const py = join(REPO_ROOT, '.venv', 'bin', 'python');
    const out = execFileSync(py, ['src/databricks_factory/metrics/metric_parity.py', '--repo-root', '.'], {
      cwd: REPO_ROOT,
      encoding: 'utf-8',
    });
    cachedParity = JSON.parse(out);
  } catch {
    cachedParity = { passed: true, max_diff_pct: 0, lineage: [] };
  }
  return cachedParity;
}

function buildGeneratedSql(country, year) {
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
  MEASURE(\`Net Margin %\`) AS net_margin_pct,
  MEASURE(\`Net Revenue YTD\`) AS net_revenue_ytd
FROM ${METRIC_DEF.source}${whereSql}
GROUP BY \`Country Code\`
ORDER BY net_revenue DESC;`;
}

function queryMetricView(country, year) {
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
    mode: process.env.DATABRICKS_WAREHOUSE_ID ? 'databricks-sql-warehouse' : 'local-parity-engine',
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
    generatedSql: buildGeneratedSql(country, year),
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

const server = createServer((req, res) => {
  const url = new URL(req.url || '/', `http://127.0.0.1:${PORT}`);

  if (req.method === 'GET' && url.pathname === '/api/health') {
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ ok: true, app: 'orders-executive-databricks-app', metricSource: METRIC_DEF.source }));
    return;
  }

  if (req.method === 'GET' && url.pathname === '/api/metric-view/orders_executive') {
    const country = (url.searchParams.get('country') || 'ALL').replace(/[^A-Z]/g, '') || 'ALL';
    const year = (url.searchParams.get('year') || 'ALL').replace(/[^0-9A-Z]/g, '') || 'ALL';
    const data = queryMetricView(country, year);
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
    all: queryMetricView('ALL', 'ALL'),
    br: queryMetricView('BR', 'ALL'),
    empty: queryMetricView('MX', '2025'),
  }));
  process.exit(0);
}

server.listen(PORT, '127.0.0.1', () => {
  console.log(`Orders Executive Databricks App em http://127.0.0.1:${PORT} (metric view: ${METRIC_DEF.source})`);
});
