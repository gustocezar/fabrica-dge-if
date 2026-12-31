import { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import type { ECharts, EChartsOption } from 'echarts';
import { Download } from 'lucide-react';

type EChartCanvasProps = {
  option: EChartsOption;
  height?: number;
  title?: string;
  subtitle?: string;
  badge?: string;
  exportFilename?: string;
  onItemClick?: (params: { name?: string; seriesName?: string; dataIndex?: number }) => void;
};

export function EChartCanvas({
  option,
  height = 320,
  title,
  subtitle,
  badge,
  exportFilename = 'grafico-bi',
  onItemClick,
}: EChartCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<ECharts | null>(null);
  const clickHandlerRef = useRef(onItemClick);
  clickHandlerRef.current = onItemClick;

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const instance = echarts.init(el, undefined, { renderer: 'canvas' });
    chartRef.current = instance;

    instance.on('click', (params) => {
      clickHandlerRef.current?.({
        name: typeof params.name === 'string' ? params.name : undefined,
        seriesName: typeof params.seriesName === 'string' ? params.seriesName : undefined,
        dataIndex: typeof params.dataIndex === 'number' ? params.dataIndex : undefined,
      });
    });

    const observer = new ResizeObserver(() => {
      instance.resize();
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      instance.dispose();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (chartRef.current) {
      chartRef.current.setOption(option, { notMerge: true, lazyUpdate: false });
    }
  }, [option]);

  const handleDownloadPng = () => {
    if (!chartRef.current) return;
    const url = chartRef.current.getDataURL({
      type: 'png',
      pixelRatio: 2,
      backgroundColor: 'transparent',
    });
    const link = document.createElement('a');
    link.href = url;
    link.download = `${exportFilename}.png`;
    link.click();
  };

  return (
    <div className="panel chart-panel">
      {(title || badge) && (
        <div className="panel-head">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p className="panel-sub">{subtitle}</p>}
          </div>
          <div className="panel-actions">
            {badge && <span className="tag">{badge}</span>}
            <button
              type="button"
              className="btn icon-btn"
              onClick={handleDownloadPng}
              title="Exportar gráfico como PNG"
              aria-label={`Exportar ${title || 'gráfico'} como PNG`}
            >
              <Download size={14} />
              <span>PNG</span>
            </button>
          </div>
        </div>
      )}
      <div
        ref={containerRef}
        className="echart-host"
        role="img"
        aria-label={title ? `${title}${subtitle ? ` — ${subtitle}` : ''}` : 'Gráfico analítico interativo'}
        style={{ width: '100%', height: `${height}px` }}
      />
    </div>
  );
}
