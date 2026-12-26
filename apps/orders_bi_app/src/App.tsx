import { useEffect, useState } from 'react';

type CountryRow = {
  country: string;
  currency?: string;
  gross: number;
  net: number;
  orders: number;
  avgTicket: number;
  marginPct: number;
};

type CurrencySummary = {
  currency: string;
  country: string;
  grossRevenue: number;
  netRevenue: number;
  completedOrders: number;
  averageTicket: number;
  netMarginPct: number;
  netRevenueYtd: number | null;
};

type LineageRow = {
  measure: string;
  pbi_dax: string;
  uc_sql: string;
};

type MetricResponse = {
  metricKey: string;
  source: string;
  executor: string;
  mode: string;
  demoMode?: boolean;
  demoNotice?: string | null;
  mixedCurrencies?: boolean;
  currenciesPresent?: string[];
  currencyNotice?: string | null;
  consolidatedBrl?: {
    currency: string;
    fxSource: string;
    grossRevenue: number;
    netRevenue: number;
    discountAmount: number;
    completedOrders: number;
    averageTicket: number;
    netMarginPct: number;
  } | null;
  ytdYear?: number | null;
  freshness: string;
  periodLabel: string;
  rowCount: number;
  summary: {
    currency?: string | null;
    mixedCurrencies?: boolean;
    grossRevenue: number | null;
    netRevenue: number | null;
    completedOrders: number;
    averageTicket: number | null;
    netMarginPct: number | null;
    netRevenueYtd: number | null;
  } | null;
  byCurrency?: CurrencySummary[];
  byCountry: CountryRow[];
  generatedSql: string;
  parity: {
    passed: boolean;
    status?: string;
    expired?: boolean;
    ageDays?: number | null;
    maxAgeDays?: number;
    datasetScope?: string;
    maxDiffPct: number | null;
    comparisonsCount: number | null;
    validatedAt?: string | null;
    lineage?: LineageRow[];
  } | null;
};

const CURRENCY_PREFIX: Record<string, string> = { BRL: 'R$', USD: 'US$', MXN: 'MX$' };
const fmtCurrency = (v: number | null | undefined, ccy?: string | null) => {
  if (v == null || !Number.isFinite(v)) return '—';
  const sym = (ccy && CURRENCY_PREFIX[ccy]) || (ccy || '');
  return `${sym ? sym + ' ' : ''}${v.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};
const fmtInt = (v: number) => Math.round(v).toLocaleString('pt-BR');
const fmtPct = (v: number) => (v * 100).toFixed(1) + '%';

export default function App() {
  const [country, setCountry] = useState('ALL');
  const [year, setYear] = useState('ALL');
  const [data, setData] = useState<MetricResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedSql, setCopiedSql] = useState(false);

  async function loadData(c: string, y: string) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`/api/metric-view/orders_executive?country=${encodeURIComponent(c)}&year=${encodeURIComponent(y)}`);
      if (!res.ok) {
        setData(null);
        throw new Error(`Falha HTTP ${res.status} ao consultar Unity Catalog Metric View (nenhum KPI de exemplo exibido)`);
      }
      const json: MetricResponse = await res.json();
      setData(json);
    } catch (e) {
      setData(null);
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData(country, year);
  }, [country, year]);

  const maxNet = Math.max(1, ...(data?.byCountry.map((r) => r.net) || [1]));

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <div className="kicker">DEM-002 • DATABRICKS APP (REACT + UNITY CATALOG METRIC VIEW YAML 1.1)</div>
          <h1>Orders Executive — Receita Líquida e Rentabilidade por País</h1>
          <p className="subtitle">
            Migrado do Power BI <code>bi/orders_executive</code> (PBIP/TMDL + PBIR 2.15) para camada semântica governada{' '}
            <code>{data?.source || 'dev_analytics.orders_medallion_dev.orders_executive_metrics'}</code>
          </p>
        </div>
        <div className="badges">
          <span className={`badge ${data?.parity?.passed ? 'ok' : 'info'}`}>
            {data?.parity
              ? `${!data.demoMode && data.parity.datasetScope === 'sample-data' ? 'Paridade (dados de exemplo)' : 'Paridade'}: ${
                  data.parity.expired
                    ? 'EXPIRADA'
                    : data.parity.passed
                      ? 'PASS'
                      : (data.parity.status || 'FAIL')
                }${data.parity.maxDiffPct != null ? ` (${Number(data.parity.maxDiffPct).toFixed(2)}%)` : ''}`
              : 'Sem prova de paridade'}
          </span>
          <span className="badge info">Executor: {data?.executor || 'user'} (OBO UC)</span>
        </div>
      </header>

      <section className="toolbar" aria-label="Filtros analíticos">
        <div className="filter-group">
          <label htmlFor="countrySel">País</label>
          <select id="countrySel" value={country} onChange={(e) => setCountry(e.target.value)}>
            <option value="ALL">Todos os Países</option>
            <option value="BR">BR — Brasil</option>
            <option value="US">US — Estados Unidos</option>
            <option value="MX">MX — México</option>
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="yearSel">Ano</label>
          <select id="yearSel" value={year} onChange={(e) => setYear(e.target.value)}>
            <option value="ALL">2025–2026 (Todos)</option>
            <option value="2026">2026 (Atual)</option>
            <option value="2025">2025 (Ano Anterior)</option>
          </select>
        </div>
        <button className="btn" onClick={() => { setCountry('ALL'); setYear('ALL'); }}>
          Limpar Filtros
        </button>
        <div className="freshness">
          Fonte: <strong>{data?.mode || '...'}</strong> • Atualizado: {data ? new Date(data.freshness).toLocaleTimeString('pt-BR') : '—'}
        </div>
      </section>

      {data?.demoMode && (
        <div className="state-box" role="status" style={{ borderColor: '#f59e0b', background: 'rgba(245, 158, 11, 0.14)', color: '#fde68a' }}>
          <strong>⚠️ MODO DEMONSTRAÇÃO LOCAL:</strong> {data.demoNotice || 'Dados sintéticos de exemplo (sem conexão Databricks ativa).'}
        </div>
      )}

      {error && (
        <div className="state-box error" role="alert">
          <strong>Erro ao carregar métricas:</strong> {error}
          <button className="btn" onClick={() => loadData(country, year)}>Tentar novamente</button>
        </div>
      )}

      {loading && (
        <div className="kpi-grid" aria-busy="true">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="kpi-card skeleton">
              <div className="sk-line sm" />
              <div className="sk-line lg" />
              <div className="sk-line md" />
            </div>
          ))}
        </div>
      )}

      {!loading && !error && data && data.rowCount === 0 && (
        <div className="state-box empty">
          <h3>Nenhum pedido encontrado para {country} em {year}</h3>
          <p>A combinação de filtros selecionada não retornou linhas na tabela Gold. Limpe os filtros para restaurar a visão executiva.</p>
          <button className="btn primary" onClick={() => { setCountry('ALL'); setYear('ALL'); }}>
            Restaurar Todos os Filtros
          </button>
        </div>
      )}

      {!loading && !error && data && data.summary && data.rowCount > 0 && (
        <>
          {data.mixedCurrencies ? (
            <>
              <div className="state-box" role="status" style={{ borderColor: '#38bdf8', background: 'rgba(56, 189, 248, 0.12)', color: '#e0f2fe' }}>
                <strong>💱 Moedas distintas ({(data.currenciesPresent || []).join(', ')}):</strong>{' '}
                {data.currencyNotice || 'Totais consolidados entre países bloqueados até definição da moeda base e fonte FX; valores exibidos por moeda nativa.'}
              </div>
              <section className="kpi-grid">
                {data.consolidatedBrl && (
                  <article className="kpi-card highlight">
                    <div className="kpi-label">Consolidado em BRL (R$ — BCB PTAX USD + Frankfurter/BCE MXN)</div>
                    <div className="kpi-value">{fmtCurrency(data.consolidatedBrl.netRevenue, 'BRL')}</div>
                    <div className="kpi-meta">
                      Bruta: {fmtCurrency(data.consolidatedBrl.grossRevenue, 'BRL')} • Ticket: {fmtCurrency(data.consolidatedBrl.averageTicket, 'BRL')} • Margem {fmtPct(data.consolidatedBrl.netMarginPct)} • Fonte: {data.consolidatedBrl.fxSource}
                    </div>
                  </article>
                )}
                {(data.byCurrency || []).map((c) => (
                  <article key={c.currency} className="kpi-card highlight">
                    <div className="kpi-label">Receita Líquida ({c.currency} • {c.country})</div>
                    <div className="kpi-value">{fmtCurrency(c.netRevenue, c.currency)}</div>
                    <div className="kpi-meta">
                      Bruta: {fmtCurrency(c.grossRevenue, c.currency)} • {fmtInt(c.completedOrders)} pedidos • Margem {fmtPct(c.netMarginPct)}
                      {c.netRevenueYtd != null ? ` • YTD ${data.ytdYear || ''}: ${fmtCurrency(c.netRevenueYtd, c.currency)}` : ''}
                    </div>
                  </article>
                ))}
                <article className="kpi-card">
                  <div className="kpi-label">Pedidos Concluídos (Total)</div>
                  <div className="kpi-value">{fmtInt(data.summary.completedOrders)}</div>
                  <div className="kpi-meta">Contagem adimensional • {data.periodLabel}</div>
                </article>
              </section>
            </>
          ) : (
            <section className="kpi-grid">
              <article className="kpi-card highlight">
                <div className="kpi-label">Receita Líquida ({data.summary.currency || 'Nativa'})</div>
                <div className="kpi-value">{fmtCurrency(data.summary.netRevenue, data.summary.currency)}</div>
                <div className="kpi-meta">{data.periodLabel} • MEASURE(`Net Revenue`)</div>
              </article>
              <article className="kpi-card">
                <div className="kpi-label">Receita Bruta ({data.summary.currency || 'Nativa'})</div>
                <div className="kpi-value">{fmtCurrency(data.summary.grossRevenue, data.summary.currency)}</div>
                <div className="kpi-meta">{data.periodLabel} • MEASURE(`Gross Revenue`)</div>
              </article>
              <article className="kpi-card">
                <div className="kpi-label">Pedidos Concluídos</div>
                <div className="kpi-value">{fmtInt(data.summary.completedOrders)}</div>
                <div className="kpi-meta">Status COMPLETED • MEASURE(`Completed Orders`)</div>
              </article>
              <article className="kpi-card">
                <div className="kpi-label">Ticket Médio ({data.summary.currency || 'Nativa'})</div>
                <div className="kpi-value">{fmtCurrency(data.summary.averageTicket, data.summary.currency)}</div>
                <div className="kpi-meta">Composável • TRY_DIVIDE(Net, Orders)</div>
              </article>
              <article className="kpi-card">
                <div className="kpi-label">Margem Líquida %</div>
                <div className="kpi-value accent">{data.summary.netMarginPct != null ? fmtPct(data.summary.netMarginPct) : '—'}</div>
                <div className="kpi-meta">Rentabilidade • TRY_DIVIDE(Net, Gross)</div>
              </article>
              <article className="kpi-card">
                <div className="kpi-label">Receita Líquida YTD ({data.summary.currency || 'Nativa'})</div>
                <div className="kpi-value">{fmtCurrency(data.summary.netRevenueYtd, data.summary.currency)}</div>
                <div className="kpi-meta">Janela Cumulativa • Window Measure</div>
              </article>
            </section>
          )}

          <section className="grid-2">
            <div className="panel">
              <div className="panel-head">
                <h2>Receita Líquida por País e Moeda Nativa — {data.periodLabel}</h2>
                <span className="tag">Visual PBIR Migrado</span>
              </div>
              <div className="bars">
                {data.byCountry.map((row) => (
                  <div key={row.country} className="bar-item">
                    <div className="bar-top">
                      <strong>{row.country} ({row.currency || 'Nativa'})</strong>
                      <span>
                        {fmtCurrency(row.net, row.currency)} • <em>{fmtInt(row.orders)} pedidos ({fmtPct(row.marginPct)} margem)</em>
                      </span>
                    </div>
                    <div className="bar-track">
                      <div className="bar-fill" style={{ width: `${Math.round((row.net / maxNet) * 100)}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="panel">
              <div className="panel-head">
                <h2>Query Governada (Unity Catalog Metric View SQL)</h2>
                <button
                  className="btn"
                  onClick={() => {
                    navigator.clipboard?.writeText(data.generatedSql);
                    setCopiedSql(true);
                    setTimeout(() => setCopiedSql(false), 1500);
                  }}
                >
                  {copiedSql ? 'Copiado!' : 'Copiar SQL'}
                </button>
              </div>
              <pre className="sql-box">{data.generatedSql}</pre>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head">
              <h2>Linhagem Auditável: Power BI DAX → Unity Catalog Metric View (YAML 1.1)</h2>
              <span className={`badge ${data.parity?.passed ? 'ok' : 'info'}`}>
                {data.parity
                  ? `${!data.demoMode && data.parity.datasetScope === 'sample-data' ? 'Dados de exemplo • ' : ''}${data.parity.expired ? 'EXPIRADA • ' : ''}${data.parity.comparisonsCount ?? 0} comparações • divergência ${typeof data.parity.maxDiffPct === 'number' ? `${data.parity.maxDiffPct.toFixed(2)}%` : 'N/A'}`
                  : 'Sem prova de paridade recente'}
              </span>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Medida</th>
                    <th>Expressão DAX Original (Power BI TMDL)</th>
                    <th>Expressão Unity Catalog Metric View (YAML 1.1)</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.parity?.lineage ?? []).map((l) => (
                    <tr key={l.measure}>
                      <td><strong>{l.measure}</strong></td>
                      <td><code>{l.pbi_dax}</code></td>
                      <td><code className="sql-inline">{l.uc_sql}</code></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
