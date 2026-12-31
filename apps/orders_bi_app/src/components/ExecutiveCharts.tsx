import { useMemo } from 'react';
import * as echarts from 'echarts';
import type { EChartsOption } from 'echarts';
import { EChartCanvas } from './EChartCanvas';

export type CountryMetricRow = {
  country: string;
  currency?: string;
  gross: number;
  net: number;
  orders: number;
  avgTicket: number;
  marginPct: number;
};

type ExecutiveChartsProps = {
  rows: CountryMetricRow[];
  periodLabel: string;
  activeCountry: string;
  theme: 'dark' | 'light';
  onSelectCountry: (countryCode: string) => void;
};

const CURRENCY_PREFIX: Record<string, string> = { BRL: 'R$', USD: 'US$', MXN: 'MX$' };

function fmtNative(v: number, ccy?: string): string {
  const sym = (ccy && CURRENCY_PREFIX[ccy]) || (ccy || '');
  return `${sym ? sym + ' ' : ''}${v.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function ExecutiveCharts({
  rows,
  periodLabel,
  activeCountry,
  theme,
  onSelectCountry,
}: ExecutiveChartsProps) {
  const isDark = theme === 'dark';
  const textColor = isDark ? '#cbd5e1' : '#334155';
  const mutedColor = isDark ? '#64748b' : '#94a3b8';
  const splitLineColor = isDark ? 'rgba(148, 163, 184, 0.14)' : 'rgba(15, 23, 42, 0.08)';
  const tooltipBg = isDark ? 'rgba(15, 23, 42, 0.94)' : 'rgba(255, 255, 255, 0.96)';
  const tooltipBorder = isDark ? '#334155' : '#cbd5e1';
  const tooltipText = isDark ? '#f8fafc' : '#0f172a';

  const comboOption = useMemo<EChartsOption>(() => {
    const categories = rows.map((r) => `${r.country} (${r.currency || 'Nativa'})`);
    return {
      animationDuration: 650,
      animationEasing: 'cubicOut',
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tooltipText, fontSize: 12 },
        formatter: (params: unknown) => {
          const items = Array.isArray(params) ? params : [];
          if (!items.length) return '';
          const idx = (items[0] as { dataIndex?: number }).dataIndex ?? 0;
          const row = rows[idx];
          if (!row) return '';
          return [
            `<div style="font-weight:700;margin-bottom:6px">${row.country} · Moeda ${row.currency || 'Nativa'}</div>`,
            `<div>Receita Bruta: <strong>${fmtNative(row.gross, row.currency)}</strong></div>`,
            `<div>Receita Líquida: <strong style="color:#38bdf8">${fmtNative(row.net, row.currency)}</strong></div>`,
            `<div>Margem Líquida: <strong style="color:#34d399">${(row.marginPct * 100).toFixed(1)}%</strong></div>`,
            `<div>Pedidos Concluídos: <strong>${Math.round(row.orders).toLocaleString('pt-BR')}</strong></div>`,
            `<div style="margin-top:6px;font-size:11px;color:#94a3b8">Clique para aplicar cross-filter</div>`,
          ].join('');
        },
      },
      toolbox: {
        top: 0,
        right: 6,
        feature: {
          saveAsImage: { show: false },
          magicType: { type: ['bar', 'line'], title: { bar: 'Barras', line: 'Linhas' } },
        },
        iconStyle: { borderColor: mutedColor },
      },
      legend: {
        top: 2,
        left: 0,
        textStyle: { color: textColor, fontSize: 12 },
      },
      grid: { left: 64, right: 64, top: 68, bottom: 32 },
      xAxis: {
        type: 'category',
        data: categories,
        axisLabel: { color: textColor, fontWeight: 600 },
        axisLine: { lineStyle: { color: splitLineColor } },
      },
      yAxis: [
        {
          type: 'value',
          name: 'Moeda Nativa',
          nameGap: 16,
          nameTextStyle: { color: mutedColor, fontSize: 11, align: 'left' },
          axisLabel: {
            color: mutedColor,
            formatter: (v: number) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : String(v)),
          },
          splitLine: { lineStyle: { color: splitLineColor, type: 'dashed' } },
        },
        {
          type: 'value',
          name: 'Margem %',
          nameGap: 16,
          min: 0,
          max: 100,
          nameTextStyle: { color: '#34d399', fontSize: 11, align: 'right' },
          axisLabel: { color: '#34d399', formatter: '{value}%' },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: 'Receita Bruta',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: {
            borderRadius: [8, 8, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(148, 163, 184, 0.65)' },
              { offset: 1, color: 'rgba(100, 116, 139, 0.25)' },
            ]),
          },
          data: rows.map((r) => ({
            value: Number(r.gross.toFixed(2)),
            itemStyle:
              activeCountry !== 'ALL' && activeCountry !== r.country ? { opacity: 0.35 } : undefined,
          })),
        },
        {
          name: 'Receita Líquida',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: {
            borderRadius: [8, 8, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: '#38bdf8' },
              { offset: 1, color: '#2563eb' },
            ]),
          },
          data: rows.map((r) => ({
            value: Number(r.net.toFixed(2)),
            itemStyle:
              activeCountry !== 'ALL' && activeCountry !== r.country ? { opacity: 0.35 } : undefined,
          })),
        },
        {
          name: 'Margem Líquida %',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbol: 'circle',
          symbolSize: 9,
          lineStyle: { width: 3, color: '#34d399' },
          itemStyle: { color: '#34d399', borderColor: isDark ? '#0f172a' : '#ffffff', borderWidth: 2 },
          data: rows.map((r) => Number((r.marginPct * 100).toFixed(2))),
        },
      ],
    };
  }, [rows, activeCountry, isDark, textColor, mutedColor, splitLineColor, tooltipBg, tooltipBorder, tooltipText]);

  const donutOption = useMemo<EChartsOption>(() => {
    const totalOrders = rows.reduce((acc, r) => acc + r.orders, 0);
    const palette = ['#38bdf8', '#818cf8', '#34d399', '#f59e0b', '#f472b6'];
    return {
      animationDuration: 700,
      tooltip: {
        trigger: 'item',
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tooltipText, fontSize: 12 },
        formatter: (p: unknown) => {
          const item = p as { name?: string; value?: number; percent?: number };
          return `<strong>${item.name}</strong><br/>Pedidos: <strong>${Math.round(item.value ?? 0).toLocaleString('pt-BR')}</strong> (${item.percent ?? 0}%)<br/><span style="font-size:11px;color:#94a3b8">Clique para filtrar país</span>`;
        },
      },
      legend: {
        bottom: 0,
        textStyle: { color: textColor, fontSize: 12 },
      },
      title: {
        text: Math.round(totalOrders).toLocaleString('pt-BR'),
        subtext: 'Pedidos',
        left: 'center',
        top: '39%',
        textStyle: { color: isDark ? '#f8fafc' : '#0f172a', fontSize: 22, fontWeight: 800 },
        subtextStyle: { color: mutedColor, fontSize: 11, fontWeight: 600 },
      },
      series: [
        {
          name: 'Pedidos por País',
          type: 'pie',
          radius: ['54%', '78%'],
          center: ['50%', '46%'],
          avoidLabelOverlap: true,
          itemStyle: {
            borderRadius: 8,
            borderColor: isDark ? '#0f172a' : '#ffffff',
            borderWidth: 3,
          },
          label: { show: false },
          emphasis: { scale: true, scaleSize: 8 },
          color: palette,
          data: rows.map((r) => ({ name: r.country, value: Math.round(r.orders) })),
        },
      ],
    };
  }, [rows, isDark, textColor, mutedColor, tooltipBg, tooltipBorder, tooltipText]);

  const ticketOption = useMemo<EChartsOption>(() => {
    return {
      animationDuration: 650,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: { color: tooltipText, fontSize: 12 },
        formatter: (params: unknown) => {
          const items = Array.isArray(params) ? params : [];
          if (!items.length) return '';
          const idx = (items[0] as { dataIndex?: number }).dataIndex ?? 0;
          const row = rows[idx];
          if (!row) return '';
          return `<strong>${row.country} (${row.currency || 'Nativa'})</strong><br/>Ticket Médio: <strong style="color:#a78bfa">${fmtNative(row.avgTicket, row.currency)}</strong><br/>Pedidos: <strong>${Math.round(row.orders).toLocaleString('pt-BR')}</strong>`;
        },
      },
      grid: { left: 70, right: 64, top: 18, bottom: 24 },
      xAxis: {
        type: 'value',
        axisLabel: { color: mutedColor },
        splitLine: { lineStyle: { color: splitLineColor, type: 'dashed' } },
      },
      yAxis: {
        type: 'category',
        data: rows.map((r) => `${r.country} (${r.currency || 'Nativa'})`),
        axisLabel: { color: textColor, fontWeight: 600 },
        axisLine: { lineStyle: { color: splitLineColor } },
      },
      series: [
        {
          name: 'Ticket Médio',
          type: 'bar',
          barMaxWidth: 26,
          itemStyle: {
            borderRadius: [0, 8, 8, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
              { offset: 0, color: '#6366f1' },
              { offset: 1, color: '#a855f7' },
            ]),
          },
          label: {
            show: true,
            position: 'right',
            color: textColor,
            fontWeight: 600,
            fontSize: 11,
            formatter: (p: unknown) => {
              const idx = (p as { dataIndex?: number }).dataIndex ?? 0;
              const row = rows[idx];
              return row ? fmtNative(row.avgTicket, row.currency) : '';
            },
          },
          data: rows.map((r) => Number(r.avgTicket.toFixed(2))),
        },
      ],
    };
  }, [rows, textColor, mutedColor, splitLineColor, tooltipBg, tooltipBorder, tooltipText]);

  const handleBarClick = (params: { dataIndex?: number; name?: string }) => {
    if (typeof params.dataIndex === 'number' && rows[params.dataIndex]) {
      const code = rows[params.dataIndex].country;
      onSelectCountry(activeCountry === code ? 'ALL' : code);
    } else if (params.name) {
      const code = params.name.split(' ')[0];
      onSelectCountry(activeCountry === code ? 'ALL' : code);
    }
  };

  return (
    <section className="charts-grid" aria-label="Gráficos interativos Apache ECharts">
      <div className="chart-span-2">
        <EChartCanvas
          title={`Receita Bruta vs. Líquida & Margem % por País — ${periodLabel}`}
          subtitle="Clique em qualquer barra para aplicar cross-filter em toda a página (moeda nativa por país)"
          badge="Apache ECharts • Combo Interativo"
          exportFilename="receita-margem-por-pais"
          option={comboOption}
          height={330}
          onItemClick={handleBarClick}
        />
      </div>
      <EChartCanvas
        title="Participação de Pedidos Concluídos"
        subtitle="Distribuição adimensional por país (clique para filtrar)"
        badge="Donut Interativo"
        exportFilename="participacao-pedidos"
        option={donutOption}
        height={290}
        onItemClick={handleBarClick}
      />
      <EChartCanvas
        title="Ticket Médio por País (Moeda Nativa)"
        subtitle="TRY_DIVIDE(Net Revenue, Completed Orders) governado na Metric View"
        badge="Comparativo Horizontal"
        exportFilename="ticket-medio-pais"
        option={ticketOption}
        height={290}
        onItemClick={handleBarClick}
      />
    </section>
  );
}
