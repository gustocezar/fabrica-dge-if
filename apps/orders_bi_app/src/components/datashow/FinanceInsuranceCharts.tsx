import { useMemo } from 'react';
import * as echarts from 'echarts';
import type { EChartsOption } from 'echarts';
import { EChartCanvas } from '../EChartCanvas';
import type { CountryMetricRow } from '../ExecutiveCharts';
import type { ConsolidatedBrlData } from './dataShowCatalog';

const CURRENCY_PREFIX: Record<string, string> = { BRL: 'R$', USD: 'US$', MXN: 'MX$' };

function fmtCurrency(v: number, ccy?: string | null): string {
  const sym = (ccy && CURRENCY_PREFIX[ccy]) || ccy || '';
  return `${sym ? `${sym} ` : ''}${v.toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

type ThemeMode = 'dark' | 'light';

function themeTokens(theme: ThemeMode) {
  const isDark = theme === 'dark';
  return {
    isDark,
    textColor: isDark ? '#cbd5e1' : '#334155',
    mutedColor: isDark ? '#94a3b8' : '#64748b',
    splitLineColor: isDark ? 'rgba(148, 163, 184, 0.14)' : 'rgba(15, 23, 42, 0.08)',
    tooltipBg: isDark ? 'rgba(15, 23, 42, 0.95)' : 'rgba(255, 255, 255, 0.97)',
    tooltipBorder: isDark ? '#334155' : '#cbd5e1',
    tooltipText: isDark ? '#f8fafc' : '#0f172a',
  };
}

type FinanceWaterfallProps = {
  mixedCurrencies: boolean;
  consolidatedBrl: ConsolidatedBrlData | null;
  summary: {
    currency?: string | null;
    grossRevenue: number | null;
    netRevenue: number | null;
  } | null;
  periodLabel: string;
  theme: ThemeMode;
};

export function FinanceWaterfallChart({
  mixedCurrencies,
  consolidatedBrl,
  summary,
  periodLabel,
  theme,
}: FinanceWaterfallProps) {
  const tk = themeTokens(theme);

  const metrics = useMemo(() => {
    if (mixedCurrencies && consolidatedBrl) {
      return {
        currency: 'BRL',
        gross: consolidatedBrl.grossRevenue,
        discount: consolidatedBrl.discountAmount,
        net: consolidatedBrl.netRevenue,
        fxLabel: `Consolidado em BRL (${consolidatedBrl.fxSource})`,
      };
    }
    if (!mixedCurrencies && summary && summary.grossRevenue != null && summary.netRevenue != null) {
      return {
        currency: summary.currency || 'Nativa',
        gross: summary.grossRevenue,
        discount: Math.max(0, summary.grossRevenue - summary.netRevenue),
        net: summary.netRevenue,
        fxLabel: `Moeda nativa (${summary.currency || 'País filtrado'})`,
      };
    }
    return null;
  }, [mixedCurrencies, consolidatedBrl, summary]);

  const option = useMemo<EChartsOption>(() => {
    if (!metrics) return {};
    const gross = Number(metrics.gross.toFixed(2));
    const discount = Number(metrics.discount.toFixed(2));
    const net = Number(metrics.net.toFixed(2));
    const ccy = metrics.currency;

    return {
      animationDuration: 750,
      animationEasing: 'cubicOut',
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: tk.tooltipBg,
        borderColor: tk.tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tk.tooltipText, fontSize: 12 },
        formatter: (params: unknown) => {
          const items = Array.isArray(params) ? params : [];
          const step = items.find((i) => (i as { seriesName?: string }).seriesName !== 'Base') as
            | { name?: string; value?: number }
            | undefined;
          if (!step) return '';
          const val = Number(step.value || 0);
          const isDed = step.name === 'Descontos';
          return `<strong>${isDed ? 'Descontos & Deduções' : step.name}</strong><br/>Valor: <strong style="color:${
            isDed ? '#f87171' : '#34d399'
          }">${isDed ? '-' : ''}${fmtCurrency(val, ccy)}</strong>`;
        },
      },
      grid: { left: 72, right: 28, top: 44, bottom: 34 },
      xAxis: {
        type: 'category',
        data: ['Receita Bruta', 'Descontos', 'Receita Líquida'],
        axisLabel: { color: tk.textColor, fontWeight: 700, interval: 0 },
        axisLine: { lineStyle: { color: tk.splitLineColor } },
      },
      yAxis: {
        type: 'value',
        name: ccy,
        nameGap: 14,
        nameTextStyle: { color: tk.mutedColor, fontSize: 11 },
        axisLabel: {
          color: tk.mutedColor,
          formatter: (v: number) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : String(v)),
        },
        splitLine: { lineStyle: { color: tk.splitLineColor, type: 'dashed' } },
      },
      series: [
        {
          name: 'Base',
          type: 'bar',
          stack: 'pl',
          silent: true,
          itemStyle: { borderColor: 'transparent', color: 'transparent' },
          emphasis: { itemStyle: { borderColor: 'transparent', color: 'transparent' } },
          data: [0, net, 0],
        },
        {
          name: 'Ponte P&L',
          type: 'bar',
          stack: 'pl',
          barMaxWidth: 68,
          label: {
            show: true,
            position: 'top',
            color: tk.textColor,
            fontWeight: 700,
            fontSize: 11.5,
            formatter: (p: unknown) => {
              const item = p as { dataIndex?: number; value?: number };
              const v = Number(item.value || 0);
              return item.dataIndex === 1 ? `-${fmtCurrency(v, ccy)}` : fmtCurrency(v, ccy);
            },
          },
          data: [
            {
              value: gross,
              itemStyle: {
                borderRadius: [8, 8, 0, 0],
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: '#38bdf8' },
                  { offset: 1, color: '#2563eb' },
                ]),
              },
            },
            {
              value: discount,
              itemStyle: {
                borderRadius: [6, 6, 6, 6],
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: '#fb7185' },
                  { offset: 1, color: '#e11d48' },
                ]),
              },
            },
            {
              value: net,
              itemStyle: {
                borderRadius: [8, 8, 0, 0],
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: '#34d399' },
                  { offset: 1, color: '#059669' },
                ]),
              },
            },
          ],
        },
      ],
    };
  }, [metrics, tk]);

  if (!metrics) {
    return (
      <div className="panel">
        <h2>Ponte Financeira P&amp;L — Indisponível sem Câmbio</h2>
        <p className="panel-sub">
          Moedas múltiplas sem conversão FX disponível; filtre um único país ou sincronize a tabela FX.
        </p>
      </div>
    );
  }

  return (
    <EChartCanvas
      title={`Ponte Financeira P&L (Bruta → Descontos → Líquida) — ${periodLabel}`}
      subtitle={metrics.fxLabel}
      badge="Data Show • Waterfall CFO"
      exportFilename="datashow-waterfall-pl"
      option={option}
      height={320}
    />
  );
}

type MarginTargetConfig = {
  pct: number;
  owner: string;
};

type MarginGaugeProps = {
  marginPct: number | null;
  target?: MarginTargetConfig | null;
  label?: string;
  theme: ThemeMode;
};

export function MarginGaugeChart({
  marginPct,
  target = null,
  label = 'Margem Líquida Observada',
  theme,
}: MarginGaugeProps) {
  const tk = themeTokens(theme);
  const hasValidMargin = marginPct != null && Number.isFinite(marginPct);
  const pctValue = hasValidMargin ? Number((marginPct * 100).toFixed(1)) : null;
  const validTarget =
    target && Number.isFinite(target.pct) && target.owner.trim().length > 0 ? target : null;
  const delta =
    pctValue != null && validTarget ? Number((pctValue - validTarget.pct).toFixed(1)) : null;
  const arcColor =
    pctValue == null
      ? '#94a3b8'
      : validTarget
        ? pctValue >= validTarget.pct
          ? '#34d399'
          : '#f59e0b'
        : '#38bdf8';

  const option = useMemo<EChartsOption>(() => {
    if (pctValue == null) return {};
    const gaugeName =
      validTarget && delta != null
        ? `Meta ${validTarget.pct}% (${validTarget.owner}: ${delta >= 0 ? `+${delta}` : delta} p.p.)`
        : 'Margem Líquida (sem meta configurada)';
    return {
      animationDuration: 900,
      series: [
        {
          type: 'gauge',
          startAngle: 205,
          endAngle: -25,
          min: 0,
          max: 100,
          center: ['50%', '52%'],
          radius: '84%',
          progress: {
            show: true,
            width: 18,
            roundCap: true,
            itemStyle: { color: arcColor },
          },
          pointer: {
            length: '54%',
            width: 5,
            itemStyle: { color: tk.textColor },
          },
          axisLine: {
            roundCap: true,
            lineStyle: {
              width: 18,
              color: [[1, tk.isDark ? 'rgba(148, 163, 184, 0.16)' : 'rgba(15, 23, 42, 0.1)']],
            },
          },
          axisTick: { show: false },
          splitLine: { length: 10, lineStyle: { width: 2, color: tk.mutedColor } },
          axisLabel: {
            distance: 18,
            color: tk.mutedColor,
            fontSize: 11,
            formatter: '{value}%',
          },
          title: {
            offsetCenter: [0, '46%'],
            color: tk.mutedColor,
            fontSize: 11,
            fontWeight: 600,
          },
          detail: {
            valueAnimation: true,
            offsetCenter: [0, '12%'],
            fontSize: 28,
            fontWeight: 800,
            color: arcColor,
            formatter: '{value}%',
          },
          data: [
            {
              value: pctValue,
              name: gaugeName,
            },
          ],
        },
      ],
    };
  }, [pctValue, validTarget, delta, arcColor, tk]);

  if (pctValue == null) {
    return (
      <div className="panel">
        <h2>{label} — Sem dado</h2>
        <p className="panel-sub">
          Sem dado disponível para calcular a margem líquida neste recorte (nenhum valor padrão é exibido).
        </p>
      </div>
    );
  }

  return (
    <EChartCanvas
      title={label}
      subtitle="Indicador de rentabilidade líquida governado via TRY_DIVIDE(Net Revenue, Gross Revenue)"
      badge="Data Show • Margem"
      exportFilename="datashow-gauge-margem"
      option={option}
      height={320}
    />
  );
}

type PortfolioRadarProps = {
  rows: CountryMetricRow[];
  theme: ThemeMode;
};

export function PortfolioRadarChart({ rows, theme }: PortfolioRadarProps) {
  const tk = themeTokens(theme);

  const validRows = useMemo(
    () => rows.filter((r) => Number.isFinite(r.orders) && r.orders >= 0),
    [rows]
  );

  const option = useMemo<EChartsOption>(() => {
    if (validRows.length === 0) return {};
    const totalOrders = validRows.reduce((a, r) => a + r.orders, 0);
    const maxTicket = Math.max(...validRows.map((r) => r.avgTicket), 0);
    const palette = ['#38bdf8', '#a78bfa', '#34d399', '#f59e0b'];

    return {
      animationDuration: 750,
      tooltip: {
        trigger: 'item',
        backgroundColor: tk.tooltipBg,
        borderColor: tk.tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tk.tooltipText, fontSize: 12 },
      },
      legend: {
        bottom: 0,
        textStyle: { color: tk.textColor, fontSize: 12 },
      },
      radar: {
        center: ['50%', '46%'],
        radius: '62%',
        indicator: [
          { name: 'Margem Líquida %', max: 100 },
          { name: 'Share de Pedidos %', max: 100 },
          { name: 'Índice de Ticket', max: 100 },
        ],
        axisName: { color: tk.textColor, fontSize: 11, fontWeight: 600 },
        splitArea: {
          areaStyle: {
            color: tk.isDark
              ? ['rgba(56, 189, 248, 0.03)', 'rgba(99, 102, 241, 0.06)']
              : ['rgba(14, 165, 233, 0.04)', 'rgba(99, 102, 241, 0.08)'],
          },
        },
        splitLine: { lineStyle: { color: tk.splitLineColor } },
        axisLine: { lineStyle: { color: tk.splitLineColor } },
      },
      series: [
        {
          name: 'Comparativo de Pedidos por País (3 Dimensões)',
          type: 'radar',
          data: validRows.map((r, idx) => {
            const marginScore = Number((r.marginPct * 100).toFixed(1));
            const shareScore =
              totalOrders > 0 ? Number(((r.orders / totalOrders) * 100).toFixed(1)) : 0;
            const ticketIndex =
              maxTicket > 0 ? Number(((r.avgTicket / maxTicket) * 100).toFixed(1)) : 0;
            const c = palette[idx % palette.length];
            return {
              name: `${r.country} (${r.currency || 'Nativa'})`,
              value: [marginScore, shareScore, ticketIndex],
              lineStyle: { width: 2.5, color: c },
              itemStyle: { color: c },
              areaStyle: { color: c, opacity: 0.16 },
            };
          }),
        },
      ],
    };
  }, [validRows, tk]);

  if (validRows.length === 0) {
    return (
      <div className="panel">
        <h2>Radar Comparativo por País — Sem dado</h2>
        <p className="panel-sub">Sem pedidos disponíveis no recorte selecionado.</p>
      </div>
    );
  }

  return (
    <EChartCanvas
      title="Radar Comparativo por País (3 Dimensões Normalizadas)"
      subtitle="Margem Líquida %, Share de Pedidos % e Índice de Ticket (0–100) sem mistura cambial"
      badge="Data Show • Radar 3D"
      exportFilename="datashow-radar-pedidos"
      option={option}
      height={320}
    />
  );
}

type OperationalScatterProps = {
  rows: CountryMetricRow[];
  activeCountry: string;
  theme: ThemeMode;
  onSelectCountry: (countryCode: string) => void;
};

export function OperationalScatterChart({
  rows,
  activeCountry,
  theme,
  onSelectCountry,
}: OperationalScatterProps) {
  const tk = themeTokens(theme);

  const option = useMemo<EChartsOption>(() => {
    const maxTicket = Math.max(...rows.map((r) => r.avgTicket), 1);
    const palette = ['#38bdf8', '#a78bfa', '#34d399', '#f59e0b'];

    return {
      animationDuration: 700,
      tooltip: {
        trigger: 'item',
        backgroundColor: tk.tooltipBg,
        borderColor: tk.tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tk.tooltipText, fontSize: 12 },
        formatter: (p: unknown) => {
          const item = p as { dataIndex?: number };
          const row = rows[item.dataIndex ?? 0];
          if (!row) return '';
          return [
            `<div style="font-weight:700;margin-bottom:5px">${row.country} · ${row.currency || 'Nativa'}</div>`,
            `<div>Pedidos Concluídos: <strong>${Math.round(row.orders).toLocaleString('pt-BR')}</strong></div>`,
            `<div>Margem Líquida: <strong style="color:#34d399">${(row.marginPct * 100).toFixed(1)}%</strong></div>`,
            `<div>Ticket Médio: <strong style="color:#f59e0b">${fmtCurrency(row.avgTicket, row.currency)}</strong></div>`,
            `<div style="margin-top:5px;font-size:11px;color:#94a3b8">Clique na bolha para filtrar o país</div>`,
          ].join('');
        },
      },
      grid: { left: 62, right: 36, top: 44, bottom: 44 },
      xAxis: {
        type: 'value',
        name: 'Pedidos Concluídos',
        nameLocation: 'middle',
        nameGap: 26,
        nameTextStyle: { color: tk.mutedColor, fontSize: 11 },
        axisLabel: { color: tk.mutedColor },
        splitLine: { lineStyle: { color: tk.splitLineColor, type: 'dashed' } },
      },
      yAxis: {
        type: 'value',
        name: 'Margem %',
        nameGap: 14,
        min: (v: { min: number }) => Math.max(0, Math.floor((v.min - 5) / 5) * 5),
        max: 100,
        splitNumber: 4,
        nameTextStyle: { color: tk.mutedColor, fontSize: 11 },
        axisLabel: { color: tk.mutedColor, formatter: '{value}%' },
        splitLine: { lineStyle: { color: tk.splitLineColor, type: 'dashed' } },
      },
      series: [
        {
          name: 'Carteiras',
          type: 'scatter',
          symbolSize: (val: number[]) => {
            const ticket = val[2] || 0;
            return Math.max(22, Math.min(62, Math.round((ticket / maxTicket) * 58)));
          },
          label: {
            show: true,
            position: 'top',
            color: tk.textColor,
            fontWeight: 700,
            fontSize: 11.5,
            formatter: (p: unknown) => {
              const idx = (p as { dataIndex?: number }).dataIndex ?? 0;
              return rows[idx] ? `${rows[idx].country} (${rows[idx].currency || ''})` : '';
            },
          },
          data: rows.map((r, idx) => ({
            value: [
              Math.round(r.orders),
              Number((r.marginPct * 100).toFixed(2)),
              Number(r.avgTicket.toFixed(2)),
            ],
            name: r.country,
            itemStyle: {
              color: palette[idx % palette.length],
              opacity: activeCountry !== 'ALL' && activeCountry !== r.country ? 0.35 : 0.86,
              borderColor: tk.isDark ? '#0f172a' : '#ffffff',
              borderWidth: 2,
              shadowBlur: 14,
              shadowColor: 'rgba(56, 189, 248, 0.25)',
            },
          })),
        },
      ],
    };
  }, [rows, activeCountry, tk]);

  return (
    <EChartCanvas
      title="Dispersão Operacional: Volume × Margem % × Ticket (Outliers)"
      subtitle="Tamanho da bolha proporcional ao ticket médio • Clique em qualquer bolha para cross-filter"
      badge="Data Show • Scatter / Bubble"
      exportFilename="datashow-scatter-outliers"
      option={option}
      height={320}
      onItemClick={(p) => {
        if (typeof p.dataIndex === 'number' && rows[p.dataIndex]) {
          const code = rows[p.dataIndex].country;
          onSelectCountry(activeCountry === code ? 'ALL' : code);
        }
      }}
    />
  );
}
