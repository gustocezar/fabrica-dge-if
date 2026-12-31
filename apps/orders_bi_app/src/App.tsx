import { useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Check,
  Copy,
  FilterX,
  Info,
  Layers,
  Moon,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Sun,
  TrendingUp,
  X,
} from 'lucide-react';
import { ExecutiveCharts, type CountryMetricRow } from './components/ExecutiveCharts';
import { CountryMatrixTable, LineageDataTable, type LineageItem } from './components/LineageDataTable';
import { DataShowGallery } from './components/datashow/DataShowGallery';
import {
  DATA_SHOW_MODELS,
  computeFinancialInsights,
  type AgenticRoutingResult,
  type ConsolidatedBrlData,
  type DataShowModelId,
} from './components/datashow/dataShowCatalog';
import {
  FinanceWaterfallChart,
  InsuranceFunnelChart,
  InsuranceRadarChart,
  MarginGaugeChart,
  OperationalScatterChart,
} from './components/datashow/FinanceInsuranceCharts';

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
  consolidatedBrl?: ConsolidatedBrlData | null;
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
  byCountry: CountryMetricRow[];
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
    lineage?: LineageItem[];
  } | null;
};

const CURRENCY_PREFIX: Record<string, string> = { BRL: 'R$', USD: 'US$', MXN: 'MX$' };
const fmtCurrency = (v: number | null | undefined, ccy?: string | null) => {
  if (v == null || !Number.isFinite(v)) return '—';
  const sym = (ccy && CURRENCY_PREFIX[ccy]) || ccy || '';
  return `${sym ? `${sym} ` : ''}${v.toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
};
const fmtInt = (v: number) => Math.round(v).toLocaleString('pt-BR');
const fmtPct = (v: number) => `${(v * 100).toFixed(1)}%`;

function cleanDemoNotice(notice?: string | null): string {
  const fallback = 'Exibindo dados sintéticos de exemplo (sem conexão Databricks ativa).';
  if (!notice) return fallback;
  return notice.replace(/^modo demonstração local\s*:\s*/i, '').trim() || fallback;
}

export default function App() {
  const [country, setCountry] = useState('ALL');
  const [year, setYear] = useState('ALL');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [activeModel, setActiveModel] = useState<DataShowModelId>('c-level-boardroom');
  const [agenticResult, setAgenticResult] = useState<AgenticRoutingResult | null>(null);
  const [showQuickTip, setShowQuickTip] = useState(true);
  const [data, setData] = useState<MetricResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedSql, setCopiedSql] = useState(false);
  const stageRef = useRef<HTMLDivElement | null>(null);

  async function loadData(c: string, y: string) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(
        `/api/metric-view/orders_executive?country=${encodeURIComponent(c)}&year=${encodeURIComponent(y)}`
      );
      if (!res.ok) {
        setData(null);
        throw new Error(
          `Falha HTTP ${res.status} ao consultar a base de métricas (nenhum KPI de exemplo exibido)`
        );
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

  const activeModelMeta = useMemo(
    () => DATA_SHOW_MODELS.find((m) => m.id === activeModel) || DATA_SHOW_MODELS[0],
    [activeModel]
  );

  const financialInsights = useMemo(
    () => (data && data.rowCount > 0 ? computeFinancialInsights(data) : []),
    [data]
  );

  const activeMarginPct = useMemo(() => {
    if (!data) return null;
    if (data.mixedCurrencies && data.consolidatedBrl) return data.consolidatedBrl.netMarginPct;
    if (data.summary?.netMarginPct != null) return data.summary.netMarginPct;
    if (data.byCountry.length > 0) {
      return data.byCountry.reduce((acc, r) => acc + r.marginPct, 0) / data.byCountry.length;
    }
    return null;
  }, [data]);

  const parityBadgeText = data?.parity
    ? `${!data.demoMode && data.parity.datasetScope === 'sample-data' ? 'Dados de exemplo • ' : ''}${
        data.parity.expired ? 'EXPIRADA • ' : ''
      }${data.parity.comparisonsCount ?? 0} comparações • divergência ${
        typeof data.parity.maxDiffPct === 'number' ? `${data.parity.maxDiffPct.toFixed(2)}%` : 'N/A'
      }`
    : 'Sem prova de paridade recente';

  const handleSelectDataShowModel = (
    modelId: DataShowModelId,
    meta?: AgenticRoutingResult | null,
    options?: { scrollToStage?: boolean }
  ) => {
    setActiveModel(modelId);
    setAgenticResult(meta ?? null);
    if (options?.scrollToStage) {
      window.setTimeout(() => {
        stageRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 80);
    }
  };

  const copySqlText = (sql: string) => {
    const finish = () => {
      setCopiedSql(true);
      window.setTimeout(() => setCopiedSql(false), 2000);
    };
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(sql).then(finish).catch(() => {
        try {
          const ta = document.createElement('textarea');
          ta.value = sql;
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          document.execCommand('copy');
          document.body.removeChild(ta);
        } catch {
          // fallback silencioso
        }
        finish();
      });
    } else {
      try {
        const ta = document.createElement('textarea');
        ta.value = sql;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
      } catch {
        // fallback silencioso
      }
      finish();
    }
  };

  return (
    <div className="app-root" data-theme={theme}>
      <div className="app-shell">
        <header className="topbar">
          <div>
            <div className="kicker">
              <Layers size={13} />
              <span>PAINEL EXECUTIVO • DATA SHOW FINANÇAS &amp; SEGUROS</span>
            </div>
            <h1>Orders Executive — Receita, Margem &amp; Carteira</h1>
            <p className="subtitle">
              Indicadores governados com troca instantânea entre 6 visões analíticas — detalhes técnicos disponíveis em{' '}
              <strong>Auditoria &amp; SQL</strong>.
            </p>
          </div>
          <div className="badges">
            <span
              className={`badge ${data?.parity?.passed ? 'ok' : 'info'}`}
              title={`Fonte: ${data?.source || 'orders_executive_metrics'} • Executor: ${data?.executor || 'user'}`}
            >
              <ShieldCheck size={13} />
              <span>
                {data?.parity
                  ? `${!data.demoMode && data.parity.datasetScope === 'sample-data' ? 'Dados conferidos (exemplo)' : 'Dados conferidos'}: ${
                      data.parity.expired ? 'EXPIRADO' : data.parity.passed ? 'OK' : data.parity.status || 'FALHA'
                    }${data.parity.maxDiffPct != null ? ` (${Number(data.parity.maxDiffPct).toFixed(2)}%)` : ''}`
                  : 'Sem conferência recente'}
              </span>
            </span>
            <button
              type="button"
              className="btn icon-btn"
              onClick={() => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))}
              aria-label="Alternar tema claro ou escuro"
            >
              {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
              <span>{theme === 'dark' ? 'Tema Claro' : 'Tema Escuro'}</span>
            </button>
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
            <label htmlFor="yearSel">Período (Ano)</label>
            <select id="yearSel" value={year} onChange={(e) => setYear(e.target.value)}>
              <option value="ALL">2025–2026 (Todos)</option>
              <option value="2026">2026 (Atual)</option>
              <option value="2025">2025 (Ano Anterior)</option>
            </select>
          </div>

          {(country !== 'ALL' || year !== 'ALL') && (
            <button
              type="button"
              className="btn icon-btn accent-btn"
              onClick={() => {
                setCountry('ALL');
                setYear('ALL');
              }}
            >
              <FilterX size={14} />
              <span>Limpar Filtros ({country}/{year})</span>
            </button>
          )}

          <div className="freshness">
            <RefreshCw size={12} />
            <span>
              {data?.demoMode ? 'Ambiente de demonstração' : 'Base conectada'} • Atualizado às{' '}
              {data ? new Date(data.freshness).toLocaleTimeString('pt-BR') : '—'}
            </span>
          </div>
        </section>

        {showQuickTip && (
          <div className="quick-tip-banner" role="note">
            <Info size={14} />
            <span>
              <strong>Primeira visita?</strong> Clique em qualquer país (cartão ou gráfico) para filtrar toda a tela, ou
              troque de visão no <strong>Data Show</strong> abaixo.
            </span>
            <button
              type="button"
              className="quick-tip-close"
              onClick={() => setShowQuickTip(false)}
              aria-label="Dispensar dica rápida"
            >
              <X size={14} />
            </button>
          </div>
        )}

        {error && (
          <div className="state-box error" role="alert">
            <strong>Erro ao carregar métricas:</strong> {error}
            <button className="btn" onClick={() => loadData(country, year)}>
              Tentar novamente
            </button>
          </div>
        )}

        {!loading && !error && data && data.rowCount === 0 && (
          <div className="state-box empty" role="status">
            <h3>
              Nenhum pedido encontrado para {country} em {year}
            </h3>
            <p>
              A combinação de filtros selecionada não possui registros. Restaure os filtros para voltar aos indicadores.
            </p>
            <button
              className="btn primary"
              onClick={() => {
                setCountry('ALL');
                setYear('ALL');
              }}
            >
              Restaurar Todos os Filtros
            </button>
          </div>
        )}

        <DataShowGallery
          activeModelId={activeModel}
          onSelectModel={handleSelectDataShowModel}
          agenticResult={agenticResult}
        />

        {data?.demoMode && (
          <div className="state-box warn" role="status">
            <strong>⚠️ Modo Demonstração Local:</strong> {cleanDemoNotice(data.demoNotice)}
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

        {!loading && !error && data && data.summary && data.rowCount > 0 && (
          <>
            {data.mixedCurrencies ? (
              <>
                <div className="state-box info-banner" role="status">
                  <strong>💱 Moedas distintas ({(data.currenciesPresent || []).join(', ')}):</strong>{' '}
                  {data.currencyNotice ||
                    'Totais consolidados exibidos em BRL com câmbio oficial (BCB PTAX USD + Frankfurter/BCE MXN) e detalhados por moeda nativa.'}
                </div>
                <section className="kpi-grid">
                  {data.consolidatedBrl && (
                    <article className="kpi-card highlight">
                      <div className="kpi-head-row">
                        <span className="kpi-label">Consolidado em BRL (BCB PTAX USD + Frankfurter/BCE MXN)</span>
                        <TrendingUp size={15} className="kpi-icon" />
                      </div>
                      <div className="kpi-value">{fmtCurrency(data.consolidatedBrl.netRevenue, 'BRL')}</div>
                      <div className="kpi-meta">
                        Bruta: {fmtCurrency(data.consolidatedBrl.grossRevenue, 'BRL')} • Ticket:{' '}
                        {fmtCurrency(data.consolidatedBrl.averageTicket, 'BRL')} • Margem{' '}
                        {fmtPct(data.consolidatedBrl.netMarginPct)}
                      </div>
                    </article>
                  )}
                  {(data.byCurrency || []).map((c) => {
                    const isSelected = country === c.country;
                    const toggleCountry = () => setCountry(isSelected ? 'ALL' : c.country);
                    return (
                      <article
                        key={c.currency}
                        role="button"
                        tabIndex={0}
                        aria-pressed={isSelected}
                        className={`kpi-card interactive-kpi ${isSelected ? 'highlight' : ''}`}
                        onClick={toggleCountry}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            toggleCountry();
                          }
                        }}
                      >
                        <div className="kpi-head-row">
                          <span className="kpi-label">
                            Receita Líquida ({c.currency} • {c.country})
                          </span>
                          <span className="margin-chip">{fmtPct(c.netMarginPct)}</span>
                        </div>
                        <div className="kpi-value">{fmtCurrency(c.netRevenue, c.currency)}</div>
                        <div className="kpi-meta">
                          Bruta: {fmtCurrency(c.grossRevenue, c.currency)} • {fmtInt(c.completedOrders)} pedidos
                          {c.netRevenueYtd != null
                            ? ` • Acumulado ${data.ytdYear || ''}: ${fmtCurrency(c.netRevenueYtd, c.currency)}`
                            : ''}
                        </div>
                        <div className="kpi-click-hint">
                          {isSelected ? 'Filtro ativo • clique para limpar' : 'Clique para filtrar este país'}
                        </div>
                      </article>
                    );
                  })}
                  <article className="kpi-card">
                    <div className="kpi-head-row">
                      <span className="kpi-label">Pedidos Concluídos (Total)</span>
                    </div>
                    <div className="kpi-value">{fmtInt(data.summary.completedOrders)}</div>
                    <div className="kpi-meta">Soma de todos os mercados • {data.periodLabel}</div>
                  </article>
                </section>
              </>
            ) : (
              <section className="kpi-grid">
                <article className="kpi-card highlight">
                  <div className="kpi-label">Receita Líquida ({data.summary.currency || 'Nativa'})</div>
                  <div className="kpi-value">{fmtCurrency(data.summary.netRevenue, data.summary.currency)}</div>
                  <div className="kpi-meta">{data.periodLabel} • Receita após descontos</div>
                </article>
                <article className="kpi-card">
                  <div className="kpi-label">Receita Bruta ({data.summary.currency || 'Nativa'})</div>
                  <div className="kpi-value">{fmtCurrency(data.summary.grossRevenue, data.summary.currency)}</div>
                  <div className="kpi-meta">{data.periodLabel} • Faturamento total</div>
                </article>
                <article className="kpi-card">
                  <div className="kpi-label">Pedidos Concluídos</div>
                  <div className="kpi-value">{fmtInt(data.summary.completedOrders)}</div>
                  <div className="kpi-meta">Pedidos faturados no período</div>
                </article>
                <article className="kpi-card">
                  <div className="kpi-label">Ticket Médio ({data.summary.currency || 'Nativa'})</div>
                  <div className="kpi-value">{fmtCurrency(data.summary.averageTicket, data.summary.currency)}</div>
                  <div className="kpi-meta">Valor líquido médio por pedido</div>
                </article>
                <article className="kpi-card">
                  <div className="kpi-label">Margem Líquida %</div>
                  <div className="kpi-value accent">
                    {data.summary.netMarginPct != null ? fmtPct(data.summary.netMarginPct) : '—'}
                  </div>
                  <div className="kpi-meta">Proporção Líquida / Bruta</div>
                </article>
                <article className="kpi-card">
                  <div className="kpi-label">Acumulado no Ano ({data.summary.currency || 'Nativa'})</div>
                  <div className="kpi-value">{fmtCurrency(data.summary.netRevenueYtd, data.summary.currency)}</div>
                  <div className="kpi-meta">Receita Líquida YTD {data.ytdYear || ''}</div>
                </article>
              </section>
            )}

            <div ref={stageRef} className="ds-stage-anchor">
              <AnimatePresence mode="wait">
                <motion.div
                  key={activeModel}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.25, ease: 'easeOut' }}
                  className="ds-stage"
                >
                  <div className="ds-stage-banner">
                    <div>
                      <span className="ds-stage-badge">{activeModelMeta.badge}</span>
                      <strong className="ds-stage-title">{activeModelMeta.name}</strong>
                      <span className="ds-stage-sub">• {activeModelMeta.audience}</span>
                    </div>
                    <span className="ds-stage-engine">{activeModelMeta.engine}</span>
                  </div>

                  {(activeModel === 'c-level-boardroom' || activeModel === 'agentic-financial-copilot') &&
                    financialInsights.length > 0 && (
                      <section className="ds-insights-grid" aria-label="Insights financeiros calculados em tempo real">
                        {financialInsights.map((ins) => (
                          <article key={ins.id} className={`ds-insight-card tone-${ins.tone}`}>
                            <div className="ds-insight-label">
                              <Sparkles size={12} />
                              <span>{ins.label}</span>
                            </div>
                            <h3>{ins.headline}</h3>
                            <p>{ins.detail}</p>
                          </article>
                        ))}
                      </section>
                    )}

                  {activeModel === 'c-level-boardroom' && (
                    <ExecutiveCharts
                      rows={data.byCountry}
                      periodLabel={data.periodLabel}
                      activeCountry={country}
                      theme={theme}
                      onSelectCountry={setCountry}
                    />
                  )}

                  {activeModel === 'finance-pl-waterfall' && (
                    <>
                      <section className="charts-grid" aria-label="Gráficos financeiros P&L e meta de margem">
                        <FinanceWaterfallChart
                          mixedCurrencies={Boolean(data.mixedCurrencies)}
                          consolidatedBrl={data.consolidatedBrl ?? null}
                          summary={data.summary}
                          periodLabel={data.periodLabel}
                          theme={theme}
                        />
                        <MarginGaugeChart
                          marginPct={activeMarginPct}
                          targetPct={88}
                          label="Margem Líquida vs. Meta CFO (88%)"
                          theme={theme}
                        />
                      </section>
                      <CountryMatrixTable
                        rows={data.byCountry}
                        activeCountry={country}
                        onSelectCountry={setCountry}
                      />
                    </>
                  )}

                  {activeModel === 'insurance-underwriting-funnel' && (
                    <>
                      <section className="charts-grid" aria-label="Gráficos atuariais e de subscrição de seguros">
                        <InsuranceFunnelChart
                          rows={data.byCountry}
                          consolidatedBrl={data.consolidatedBrl ?? null}
                          mixedCurrencies={Boolean(data.mixedCurrencies)}
                          summary={data.summary}
                          theme={theme}
                        />
                        <InsuranceRadarChart rows={data.byCountry} theme={theme} />
                        <div className="chart-span-2">
                          <MarginGaugeChart
                            marginPct={activeMarginPct}
                            targetPct={88}
                            label="Índice de Eficiência Líquida da Carteira Segurada"
                            theme={theme}
                          />
                        </div>
                      </section>
                      <CountryMatrixTable
                        rows={data.byCountry}
                        activeCountry={country}
                        onSelectCountry={setCountry}
                      />
                    </>
                  )}

                  {activeModel === 'operational-command-center' && (
                    <>
                      <section className="charts-grid" aria-label="Dispersão de outliers operacionais">
                        <div className="chart-span-2">
                          <OperationalScatterChart
                            rows={data.byCountry}
                            activeCountry={country}
                            theme={theme}
                            onSelectCountry={setCountry}
                          />
                        </div>
                      </section>
                      <ExecutiveCharts
                        rows={data.byCountry}
                        periodLabel={data.periodLabel}
                        activeCountry={country}
                        theme={theme}
                        onSelectCountry={setCountry}
                      />
                      <CountryMatrixTable
                        rows={data.byCountry}
                        activeCountry={country}
                        onSelectCountry={setCountry}
                      />
                    </>
                  )}

                  {activeModel === 'agentic-financial-copilot' && (
                    <>
                      <section className="charts-grid" aria-label="Composição agêntica P&L e Radar">
                        <FinanceWaterfallChart
                          mixedCurrencies={Boolean(data.mixedCurrencies)}
                          consolidatedBrl={data.consolidatedBrl ?? null}
                          summary={data.summary}
                          periodLabel={data.periodLabel}
                          theme={theme}
                        />
                        <InsuranceRadarChart rows={data.byCountry} theme={theme} />
                      </section>
                      <ExecutiveCharts
                        rows={data.byCountry}
                        periodLabel={data.periodLabel}
                        activeCountry={country}
                        theme={theme}
                        onSelectCountry={setCountry}
                      />
                      <section className="panel sql-panel">
                        <div className="panel-head">
                          <div>
                            <h2>Consulta Governada (SQL da Base Oficial)</h2>
                            <p className="panel-sub">
                              Fonte: <code>{data.source}</code> • Consulta real usada nos gráficos acima
                            </p>
                          </div>
                          <button
                            type="button"
                            className="btn icon-btn"
                            onClick={() => copySqlText(data.generatedSql)}
                          >
                            {copiedSql ? <Check size={14} /> : <Copy size={14} />}
                            <span>{copiedSql ? 'Copiado!' : 'Copiar SQL'}</span>
                          </button>
                        </div>
                        <pre className="sql-box">{data.generatedSql}</pre>
                      </section>
                    </>
                  )}

                  {activeModel === 'audit-lineage-inspector' && (
                    <>
                      <section className="panel sql-panel">
                        <div className="panel-head">
                          <div>
                            <h2>Consulta Governada (Unity Catalog Metric View SQL)</h2>
                            <p className="panel-sub">
                              Origem: <code>{data.source}</code> • Executor: <code>{data.executor}</code> (OBO UC)
                            </p>
                          </div>
                          <button
                            type="button"
                            className="btn icon-btn"
                            onClick={() => copySqlText(data.generatedSql)}
                          >
                            {copiedSql ? <Check size={14} /> : <Copy size={14} />}
                            <span>{copiedSql ? 'Copiado!' : 'Copiar SQL'}</span>
                          </button>
                        </div>
                        <pre className="sql-box">{data.generatedSql}</pre>
                      </section>
                      <LineageDataTable
                        lineage={data.parity?.lineage ?? []}
                        parityBadgeText={parityBadgeText}
                        parityPassed={Boolean(data.parity?.passed)}
                      />
                      <CountryMatrixTable
                        rows={data.byCountry}
                        activeCountry={country}
                        onSelectCountry={setCountry}
                      />
                    </>
                  )}
                </motion.div>
              </AnimatePresence>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
