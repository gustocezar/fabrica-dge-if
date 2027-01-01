import { createServer } from 'node:http';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const APP_ROOT = resolve(__dirname, '..');
const REPO_ROOT = resolve(APP_ROOT, '..', '..');
const DIST_DIR = join(APP_ROOT, 'dist');
const PORT = Number(process.env.DATABRICKS_APP_PORT || process.env.PORT || 4180);
const HOST = process.env.HOST || (process.env.DATABRICKS_APP_PORT ? '0.0.0.0' : '127.0.0.1');

const DEFINITIONS = JSON.parse(
  readFileSync(join(APP_ROOT, 'config', 'metric-views', 'definitions.json'), 'utf-8')
);
const METRIC_DEF = {
  ...DEFINITIONS.metricViews.orders_executive,
  source:
    process.env.METRIC_VIEW_SOURCE ||
    (process.env.FACTORY_CATALOG && process.env.FACTORY_SCHEMA
      ? `${process.env.FACTORY_CATALOG}.${process.env.FACTORY_SCHEMA}.orders_executive_metrics`
      : DEFINITIONS.metricViews.orders_executive.source),
};

// Dataset de referência alinhado 1:1 com src/databricks_factory/metrics/metric_parity.py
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
  let preFxHistoryOrdersCount = 0;
  const missingFx = [];

  for (const row of enriched) {
    if (typeof row.preFxHistoryOrders === 'number' && Number.isFinite(row.preFxHistoryOrders) && row.preFxHistoryOrders > 0) {
      preFxHistoryOrdersCount += Math.round(row.preFxHistoryOrders);
    }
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

  const preFxHistoryNotice =
    preFxHistoryOrdersCount > 0
      ? `${preFxHistoryOrdersCount} pedido(s) em moeda estrangeira com mais de 730 dias fora do histórico FX obrigatório (contagem separada).`
      : null;

  return {
    byCountry: enriched,
    byCurrency,
    currenciesPresent,
    mixedCurrencies,
    consolidatedBrl,
    consolidatedBrlReason,
    preFxHistoryOrdersCount,
    preFxHistoryNotice,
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

function parseProofWithFreshness(p, source) {
  const maxAgeDays = Number(process.env.PARITY_PROOF_MAX_AGE_DAYS || 7);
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
    maxDiffPct: p.genie_max_diff_pct ?? p.max_diff_pct ?? null,
    comparisonsCount: p.local_four_way_comparisons ?? p.comparisons_count ?? null,
    liveComparisonsCount: p.live_genie_comparisons ?? p.genie_comparisons_count ?? null,
    validatedAt,
    source,
    lineage: p.lineage || [],
  };
}

let cachedParity = undefined;
export function getParityReport() {
  if (process.env.PARITY_PROOF_PATH) {
    const proofPath = process.env.PARITY_PROOF_PATH;
    if (!existsSync(proofPath)) return null;
    try {
      const p = JSON.parse(readFileSync(proofPath, 'utf-8'));
      if (!p || typeof p !== 'object') return null;
      return parseProofWithFreshness(p, proofPath);
    } catch {
      return null;
    }
  }
  if (cachedParity !== undefined) return cachedParity;
  try {
    const py = existsSync(join(REPO_ROOT, '.venv', 'bin', 'python'))
      ? join(REPO_ROOT, '.venv', 'bin', 'python')
      : 'python3';
    const out = execFileSync(py, ['src/databricks_factory/metrics/metric_parity.py', '--repo-root', '.'], {
      cwd: REPO_ROOT,
      encoding: 'utf-8',
    });
    const parsed = JSON.parse(out);
    const passed = Boolean(parsed.passed);
    cachedParity = {
      passed,
      status: passed ? 'VALID' : 'FAILED',
      expired: false,
      ageDays: 0,
      maxAgeDays: Number(process.env.PARITY_PROOF_MAX_AGE_DAYS || 7),
      datasetScope: 'sample-data',
      maxDiffPct: parsed.max_diff_pct,
      comparisonsCount: parsed.comparisons_count,
      validatedAt: new Date().toISOString(),
      source: 'src/databricks_factory/metrics/metric_parity.py',
      lineage: parsed.lineage || [],
    };
  } catch {
    const proofPath = join(REPO_ROOT, 'docs', 'GENIE-PARITY-PROOF.json');
    if (existsSync(proofPath)) {
      try {
        const p = JSON.parse(readFileSync(proofPath, 'utf-8'));
        cachedParity = parseProofWithFreshness(p, 'docs/GENIE-PARITY-PROOF.json');
      } catch {
        cachedParity = null;
      }
    } else {
      cachedParity = null;
    }
  }
  return cachedParity;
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

async function queryLiveDatabricksMetricView(req, country, year, dateStart = '', dateEnd = '') {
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
  const parity = getParityReport();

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
    preFxHistoryOrdersCount: agg.preFxHistoryOrdersCount,
    preFxHistoryNotice: agg.preFxHistoryNotice,
    summary: agg.summary,
    byCurrency: agg.byCurrency,
    byCountry: agg.byCountry,
    generatedSql: `${countrySql};`,
    parity,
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

  const byCountryMap = new Map();
  const ytdByCountry = {};
  for (const r of filtered) {
    const cur = byCountryMap.get(r.country_code) || {
      country: r.country_code,
      currency: r.currency_code || COUNTRY_CURRENCY[r.country_code] || r.country_code,
      gross: 0,
      net: 0,
      orders: 0,
    };
    cur.gross += r.gross_revenue;
    cur.net += r.net_revenue;
    cur.orders += r.completed_orders;
    byCountryMap.set(r.country_code, cur);
    if (targetYear != null && Number(r.order_year) === targetYear) {
      ytdByCountry[r.country_code] = (ytdByCountry[r.country_code] || 0) + r.net_revenue;
    }
  }
  const rawByCountry = [...byCountryMap.values()]
    .map((c) => ({
      ...c,
      avgTicket: c.orders ? c.net / c.orders : 0,
      marginPct: c.gross ? c.net / c.gross : 0,
    }))
    .sort((a, b) => b.net - a.net);

  const agg = buildCurrencyAggregation(rawByCountry, ytdByCountry, 0, { demoMode: true });
  const parity = getParityReport();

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
    rowCount: filtered.length,
    mixedCurrencies: agg.mixedCurrencies,
    currenciesPresent: agg.currenciesPresent,
    currencyNotice: agg.currencyNotice,
    consolidatedBrl: agg.consolidatedBrl,
    consolidatedBrlReason: agg.consolidatedBrlReason,
    preFxHistoryOrdersCount: agg.preFxHistoryOrdersCount,
    preFxHistoryNotice: agg.preFxHistoryNotice,
    summary: agg.summary,
    byCurrency: agg.byCurrency,
    byCountry: agg.byCountry,
    generatedSql: `${buildCountrySql(country, year, dateStart, dateEnd)};`,
    parity,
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
    const dateStart = (url.searchParams.get('dateStart') || '').replace(/[^0-9-]/g, '');
    const dateEnd = (url.searchParams.get('dateEnd') || '').replace(/[^0-9-]/g, '');
    const databricksConfigured = Boolean(normalizeHost(process.env.DATABRICKS_HOST) && process.env.DATABRICKS_WAREHOUSE_ID);
    if (databricksConfigured) {
      try {
        const liveData = await queryLiveDatabricksMetricView(req, country, year, dateStart, dateEnd);
        if (liveData) {
          res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
          res.end(JSON.stringify(liveData));
          return;
        }
        res.writeHead(503, { 'Content-Type': 'application/json; charset=utf-8' });
        res.end(JSON.stringify({
          ok: false,
          error: 'DATABRICKS_UNAVAILABLE',
          message: 'Databricks configurado, mas sem credencial/token válido para executar a consulta ao vivo.',
          source: METRIC_DEF.source,
          demoMode: false,
          summary: null,
          byCountry: [],
          parity: getParityReport(),
        }));
        return;
      } catch (err) {
        res.writeHead(503, { 'Content-Type': 'application/json; charset=utf-8' });
        res.end(JSON.stringify({
          ok: false,
          error: 'DATABRICKS_UNAVAILABLE',
          message: `Falha ao consultar Databricks SQL Warehouse: ${String(err?.message || err)}`,
          source: METRIC_DEF.source,
          demoMode: false,
          summary: null,
          byCountry: [],
          parity: getParityReport(),
        }));
        return;
      }
    }
    const demoData = queryLocalParityMetricView(country, year, null, dateStart, dateEnd);
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify(demoData));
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

const IS_MAIN = Boolean(process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href);

if (IS_MAIN && process.argv.includes('--smoke')) {
  console.log(JSON.stringify({
    ok: true,
    metricSource: METRIC_DEF.source,
    all: queryLocalParityMetricView('ALL', 'ALL'),
    br: queryLocalParityMetricView('BR', 'ALL'),
    empty: queryLocalParityMetricView('MX', '2025'),
  }));
  process.exit(0);
}

if (IS_MAIN) {
  server.listen(PORT, HOST, () => {
    console.log(`Orders Executive Databricks App em http://${HOST}:${PORT} (metric view: ${METRIC_DEF.source})`);
  });
}
