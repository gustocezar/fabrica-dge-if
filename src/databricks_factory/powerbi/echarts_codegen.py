"""Apache ECharts + TanStack Table React Dashboard Code Generator (DEM-016).

Generates a modern, dynamic, interactive React TypeScript dashboard (`EChartsDashboard.tsx`)
from migrated Power BI metadata with:
  - Responsive Apache ECharts canvas (`echarts.init` + `ResizeObserver`)
  - Click-to-cross-filter (`selectedSlice`) + `saveAsImage` PNG toolbox
  - Dark/Light executive theme toggle
  - Explicit non-homologated warning banner whenever `dados.json` is absent
"""

from __future__ import annotations

import json
from typing import Any


def render_echarts_dashboard_tsx(
    report_title: str,
    *,
    source_sha256: str,
    measures: list[str],
    has_consulted_data: bool = False,
    framework_version: str = "v5.4.0",
) -> str:
    """Emit a standalone Apache ECharts React TSX component for a migrated Power BI report."""
    safe_title = json.dumps(report_title, ensure_ascii=False)
    safe_hash = json.dumps(source_sha256[:12], ensure_ascii=False)
    safe_measures = json.dumps(measures or ["Net Revenue"], ensure_ascii=False)
    safe_version = json.dumps(framework_version, ensure_ascii=False)
    data_flag = "true" if has_consulted_data else "false"

    return f"""// Gerado automaticamente pela Fábrica Agêntica ({framework_version}) — Apache ECharts Dinâmico
import React, {{ useEffect, useMemo, useRef, useState }} from 'react';
import * as echarts from 'echarts';
import type {{ EChartsOption }} from 'echarts';

export type DashboardRow = {{
  dimension: string;
  currency?: string;
  primaryValue: number;
  secondaryPct?: number;
}};

type EChartsDashboardProps = {{
  rows?: DashboardRow[];
  hasConsultedData?: boolean;
}};

const REPORT_TITLE = {safe_title};
const SOURCE_HASH = {safe_hash};
const FRAMEWORK_VERSION = {safe_version};
const MEASURES = {safe_measures};

export function EChartsDashboard({{
  rows = [],
  hasConsultedData = {data_flag},
}}: EChartsDashboardProps) {{
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [selectedSlice, setSelectedSlice] = useState<string | null>(null);
  const chartHostRef = useRef<HTMLDivElement | null>(null);

  const visibleRows = useMemo(
    () => (selectedSlice ? rows.filter((r) => r.dimension === selectedSlice) : rows),
    [rows, selectedSlice]
  );

  const option = useMemo<EChartsOption>(() => {{
    const isDark = theme === 'dark';
    const textColor = isDark ? '#cbd5e1' : '#334155';
    return {{
      animationDuration: 600,
      tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'shadow' }} }},
      toolbox: {{
        right: 12,
        feature: {{
          saveAsImage: {{ title: 'Exportar PNG' }},
          magicType: {{ type: ['bar', 'line'] }},
        }},
      }},
      legend: {{ textStyle: {{ color: textColor }} }},
      xAxis: {{
        type: 'category',
        data: rows.map((r) => r.dimension),
        axisLabel: {{ color: textColor }},
      }},
      yAxis: [
        {{ type: 'value', axisLabel: {{ color: textColor }} }},
        {{ type: 'value', min: 0, max: 100, axisLabel: {{ color: '#34d399', formatter: '{{value}}%' }} }},
      ],
      series: [
        {{
          name: MEASURES[0] || 'Indicador',
          type: 'bar',
          barMaxWidth: 34,
          itemStyle: {{
            borderRadius: [8, 8, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              {{ offset: 0, color: '#38bdf8' }},
              {{ offset: 1, color: '#2563eb' }},
            ]),
          }},
          data: rows.map((r) => ({{
            value: r.primaryValue,
            itemStyle: selectedSlice && selectedSlice !== r.dimension ? {{ opacity: 0.35 }} : undefined,
          }})),
        }},
        {{
          name: 'Margem / Taxa %',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          itemStyle: {{ color: '#34d399' }},
          data: rows.map((r) => Number(((r.secondaryPct ?? 0) * 100).toFixed(2))),
        }},
      ],
    }};
  }}, [rows, selectedSlice, theme]);

  useEffect(() => {{
    const el = chartHostRef.current;
    if (!el || !hasConsultedData || rows.length === 0) return;
    const chart = echarts.init(el);
    chart.setOption(option);
    chart.on('click', (params: {{ name?: string }}) => {{
      if (params.name) {{
        setSelectedSlice((prev) => (prev === params.name ? null : params.name || null));
      }}
    }});
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(el);
    return () => {{
      observer.disconnect();
      chart.dispose();
    }};
  }}, [option, hasConsultedData, rows.length]);

  return (
    <section data-theme={{theme}} style={{{{ padding: 20, fontFamily: 'Inter, system-ui, sans-serif' }}}}>
      <header style={{{{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}}}>
        <div>
          <h2 style={{{{ margin: 0 }}}}>{{REPORT_TITLE}} ({{FRAMEWORK_VERSION}})</h2>
          <small>Proveniência SHA-256: {{SOURCE_HASH}} • Medidas: {{MEASURES.join(', ')}}</small>
        </div>
        <div style={{{{ display: 'flex', gap: 8 }}}}>
          {{selectedSlice && (
            <button type="button" onClick={{() => setSelectedSlice(null)}}>
              Limpar cross-filter ({{selectedSlice}})
            </button>
          )}}
          <button type="button" onClick={{() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}}>
            Alternar Tema ({{theme}})
          </button>
        </div>
      </header>

      {{!hasConsultedData || rows.length === 0 ? (
        <div role="alert" style={{{{ padding: 14, border: '1px solid #f59e0b', borderRadius: 10 }}}}>
          <strong>Sem dados consultados no Databricks — relatório não homologado.</strong>{' '}
          Execute <code>scripts/dbx-sql-executor.py</code> para persistir <code>dados.json</code> e validar contra o Power BI Desktop.
        </div>
      ) : (
        <>
          <div ref={{chartHostRef}} style={{{{ width: '100%', height: 340 }}}} />
          <p>Linhas visíveis após cross-filter: {{visibleRows.length}}</p>
        </>
      )}}
    </section>
  );
}}
"""


def build_echarts_metadata_summary(measures: list[str]) -> dict[str, Any]:
    return {
        "engine": "apache-echarts",
        "supports_cross_filtering": True,
        "supports_dark_light": True,
        "supports_png_export": True,
        "measures_count": len(measures),
    }
