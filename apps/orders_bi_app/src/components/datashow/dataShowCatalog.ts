import type { CountryMetricRow } from '../ExecutiveCharts';

export type DataShowModelId =
  | 'c-level-boardroom'
  | 'finance-pl-waterfall'
  | 'insurance-underwriting-funnel'
  | 'operational-command-center'
  | 'agentic-financial-copilot'
  | 'audit-lineage-inspector';

export type DataShowCategory =
  | 'Executivo'
  | 'Finanças / P&L'
  | 'Seguros & Atuarial'
  | 'Operacional'
  | 'Agêntico / IA'
  | 'Auditoria & Risco';

export type DataShowComplexity = 'Simples' | 'Intermediário' | 'Avançado' | 'Dinâmico';

export type DataShowModel = {
  id: DataShowModelId;
  name: string;
  tagline: string;
  category: DataShowCategory;
  complexity: DataShowComplexity;
  badge: string;
  audience: string;
  engine: string;
  accent: string;
  gradient: string;
  visuals: string[];
  previewKind: 'combo' | 'waterfall' | 'funnel' | 'scatter' | 'agentic' | 'audit';
};

export type ConsolidatedBrlData = {
  currency: string;
  fxSource: string;
  grossRevenue: number;
  netRevenue: number;
  discountAmount: number;
  completedOrders: number;
  averageTicket: number;
  netMarginPct: number;
};

export type MetricInsightInput = {
  periodLabel: string;
  mixedCurrencies?: boolean;
  currenciesPresent?: string[];
  consolidatedBrl?: ConsolidatedBrlData | null;
  summary: {
    currency?: string | null;
    grossRevenue: number | null;
    netRevenue: number | null;
    completedOrders: number;
    averageTicket: number | null;
    netMarginPct: number | null;
  } | null;
  byCountry: CountryMetricRow[];
  parity?: {
    passed: boolean;
    comparisonsCount: number | null;
    maxDiffPct: number | null;
  } | null;
};

export type AgenticInsight = {
  id: string;
  label: string;
  headline: string;
  detail: string;
  tone: 'positive' | 'info' | 'warning';
};

export type AgenticRoutingResult = {
  modelId: DataShowModelId;
  confidence: 'high' | 'default';
  matchedKeywords: string[];
  rationale: string;
};

export const DATA_SHOW_MODELS: DataShowModel[] = [
  {
    id: 'c-level-boardroom',
    name: 'Boardroom Executivo (IBCS)',
    tagline:
      'Decisão C-Level em 10 segundos: KPIs limpos, combo Receita × Margem e participação de carteira.',
    category: 'Executivo',
    complexity: 'Simples',
    badge: 'Data Show • C-Level',
    audience: 'Diretoria & Conselho',
    engine: 'Apache ECharts + Framer Motion',
    accent: '#38bdf8',
    gradient: 'linear-gradient(135deg, rgba(56, 189, 248, 0.24), rgba(37, 99, 235, 0.14))',
    visuals: ['KPI Strip IBCS', 'Combo Receita × Margem', 'Donut Carteira'],
    previewKind: 'combo',
  },
  {
    id: 'finance-pl-waterfall',
    name: 'Ponte Financeira P&L & Margem',
    tagline:
      'CFO & Controladoria: Waterfall animado Bruta → Descontos → Líquida + Gauge de Margem vs. Meta 88%.',
    category: 'Finanças / P&L',
    complexity: 'Intermediário',
    badge: 'Data Show • CFO / P&L',
    audience: 'CFO, FP&A & Controladoria',
    engine: 'Apache ECharts + TanStack Table',
    accent: '#34d399',
    gradient: 'linear-gradient(135deg, rgba(52, 211, 153, 0.24), rgba(16, 185, 129, 0.12))',
    visuals: ['Waterfall P&L Animado', 'Gauge Margem vs. Meta', 'Ledger CSV'],
    previewKind: 'waterfall',
  },
  {
    id: 'insurance-underwriting-funnel',
    name: 'Seguros: Subscrição, Funil & Risco',
    tagline:
      'Seguros & Atuarial: Funil de retenção de prêmio, Radar multidimensional da carteira e eficiência.',
    category: 'Seguros & Atuarial',
    complexity: 'Avançado',
    badge: 'Data Show • Seguros',
    audience: 'Subscrição, Atuarial & Risco',
    engine: 'Apache ECharts + Framer Motion',
    accent: '#a78bfa',
    gradient: 'linear-gradient(135deg, rgba(167, 139, 250, 0.26), rgba(124, 58, 237, 0.14))',
    visuals: ['Funil Subscrição', 'Radar Carteira 4D', 'Gauge Eficiência'],
    previewKind: 'funnel',
  },
  {
    id: 'operational-command-center',
    name: 'Torre de Controle Operacional',
    tagline:
      'Operações & Comercial: Scatter/Bubble de outliers (Volume × Margem × Ticket) e matriz interativa.',
    category: 'Operacional',
    complexity: 'Intermediário',
    badge: 'Data Show • Operações',
    audience: 'Operações & Comercial',
    engine: 'Apache ECharts + TanStack Table',
    accent: '#f59e0b',
    gradient: 'linear-gradient(135deg, rgba(245, 158, 11, 0.24), rgba(217, 119, 6, 0.12))',
    visuals: ['Scatter/Bubble Outliers', 'Ticket Horizontal', 'Matriz Ordenável'],
    previewKind: 'scatter',
  },
  {
    id: 'agentic-financial-copilot',
    name: 'Visão Agêntica Financeira (Auto-Layout)',
    tagline:
      'Peça em linguagem natural: a vitrine seleciona gráficos, calcula insights reais e expõe o SQL.',
    category: 'Agêntico / IA',
    complexity: 'Dinâmico',
    badge: 'Data Show • Agêntico',
    audience: 'Analistas & Liderança Data-Driven',
    engine: 'Roteador Agêntico + ECharts + SQL UC',
    accent: '#22d3ee',
    gradient: 'linear-gradient(135deg, rgba(34, 211, 238, 0.26), rgba(79, 70, 229, 0.16))',
    visuals: ['Insights Calculados', 'Waterfall + Radar', 'SQL MEASURE()'],
    previewKind: 'agentic',
  },
  {
    id: 'audit-lineage-inspector',
    name: 'Auditoria, Linhagem & Compliance',
    tagline:
      'RegTech & Governança: prova de paridade, fonte FX, SQL governado e linhagem DAX → UC YAML 1.1.',
    category: 'Auditoria & Risco',
    complexity: 'Avançado',
    badge: 'Data Show • Auditoria',
    audience: 'Auditoria, Compliance & Dados',
    engine: 'TanStack Table + UC Metric View',
    accent: '#60a5fa',
    gradient: 'linear-gradient(135deg, rgba(96, 165, 250, 0.24), rgba(30, 64, 175, 0.14))',
    visuals: ['Selo Paridade & FX', 'SQL Governado', 'Tabela DAX → UC'],
    previewKind: 'audit',
  },
];

export const AGENTIC_QUICK_PROMPTS: string[] = [
  'Ponte P&L de descontos e margem vs. meta',
  'Funil de subscrição e radar de risco da carteira',
  'Outliers operacionais de ticket médio e volume',
  'Auditar linhagem DAX e SQL governado',
  'Resumo executivo C-Level simples para diretoria',
];

function normalizePt(text: string): string {
  return text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '');
}

export function resolveAgenticDataShow(prompt: string): AgenticRoutingResult {
  const q = normalizePt(prompt || '');

  const rules: Array<{ modelId: DataShowModelId; keywords: string[]; rationale: string }> = [
    {
      modelId: 'finance-pl-waterfall',
      keywords: [
        'waterfall',
        'p&l',
        'dre',
        'ponte',
        'desconto',
        'deduc',
        'cfo',
        'controladoria',
        'margem vs meta',
      ],
      rationale:
        'Ativado Ponte Financeira P&L & Margem: decompõe Receita Bruta → Descontos → Líquida com Gauge vs. Meta 88%.',
    },
    {
      modelId: 'insurance-underwriting-funnel',
      keywords: [
        'seguro',
        'subscric',
        'atuarial',
        'sinistr',
        'funil',
        'apolice',
        'proposta',
        'radar',
        'risco',
        'carteira',
      ],
      rationale:
        'Ativado Seguros: Subscrição, Funil & Risco: exibe funil de retenção de prêmio e radar 4D de saúde da carteira.',
    },
    {
      modelId: 'operational-command-center',
      keywords: [
        'operacion',
        'outlier',
        'anomalia',
        'dispers',
        'scatter',
        'bubble',
        'ticket',
        'comercial',
        'torre',
      ],
      rationale:
        'Ativado Torre de Controle Operacional: plota dispersão Volume × Margem × Ticket para detecção de outliers.',
    },
    {
      modelId: 'audit-lineage-inspector',
      keywords: [
        'audit',
        'linhagem',
        'lineage',
        'dax',
        'sql',
        'compliance',
        'governanc',
        'paridade',
        'yaml',
      ],
      rationale:
        'Ativado Auditoria, Linhagem & Compliance: destaca prova de paridade, fonte FX e rastreabilidade DAX → UC.',
    },
    {
      modelId: 'c-level-boardroom',
      keywords: ['executivo', 'c-level', 'diretoria', 'board', 'resumo', 'simples', 'visao geral'],
      rationale:
        'Ativado Boardroom Executivo (IBCS): leitura direta de KPIs, combo Receita × Margem e participação.',
    },
  ];

  for (const rule of rules) {
    const matched = rule.keywords.filter((kw) => q.includes(kw));
    if (matched.length > 0) {
      return {
        modelId: rule.modelId,
        confidence: 'high',
        matchedKeywords: matched,
        rationale: rule.rationale,
      };
    }
  }

  return {
    modelId: 'agentic-financial-copilot',
    confidence: 'default',
    matchedKeywords: [],
    rationale:
      'Ativada a Visão Agêntica Financeira (Auto-Layout): combina narrativa calculada, Waterfall P&L, Radar e SQL UC.',
  };
}

const CURRENCY_PREFIX: Record<string, string> = { BRL: 'R$', USD: 'US$', MXN: 'MX$' };

function fmtMoney(v: number, ccy?: string | null): string {
  const sym = (ccy && CURRENCY_PREFIX[ccy]) || ccy || '';
  return `${sym ? `${sym} ` : ''}${v.toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function computeFinancialInsights(data: MetricInsightInput): AgenticInsight[] {
  const insights: AgenticInsight[] = [];
  const rows = data.byCountry || [];
  if (rows.length === 0) return insights;

  const bestMargin = [...rows].sort((a, b) => b.marginPct - a.marginPct)[0];
  const topOrders = [...rows].sort((a, b) => b.orders - a.orders)[0];
  const totalOrders = rows.reduce((acc, r) => acc + r.orders, 0);

  if (bestMargin) {
    const pct = bestMargin.marginPct * 100;
    const aboveTarget = pct >= 88;
    insights.push({
      id: 'margin-leader',
      label: 'Eficiência Líquida',
      headline: `${bestMargin.country} lidera margem em ${pct.toFixed(1)}%`,
      detail: aboveTarget
        ? `Acima da meta institucional de 88,0% (+${(pct - 88).toFixed(1)} p.p.) no recorte ${data.periodLabel}.`
        : `${(88 - pct).toFixed(1)} p.p. abaixo da meta institucional de 88,0% no recorte ${data.periodLabel}.`,
      tone: aboveTarget ? 'positive' : 'warning',
    });
  }

  if (data.mixedCurrencies && data.consolidatedBrl) {
    const c = data.consolidatedBrl;
    const erosionPct = c.grossRevenue > 0 ? (c.discountAmount / c.grossRevenue) * 100 : 0;
    insights.push({
      id: 'pl-bridge',
      label: 'Ponte P&L Consolidada (BRL)',
      headline: `Erosão de descontos em ${erosionPct.toFixed(1)}% (${fmtMoney(c.discountAmount, 'BRL')})`,
      detail: `Bruta ${fmtMoney(c.grossRevenue, 'BRL')} → Líquida ${fmtMoney(c.netRevenue, 'BRL')} via ${c.fxSource}.`,
      tone: erosionPct <= 12 ? 'positive' : 'warning',
    });
  } else if (data.summary && data.summary.grossRevenue != null && data.summary.netRevenue != null) {
    const discount = Math.max(0, data.summary.grossRevenue - data.summary.netRevenue);
    const erosionPct =
      data.summary.grossRevenue > 0 ? (discount / data.summary.grossRevenue) * 100 : 0;
    insights.push({
      id: 'pl-bridge-native',
      label: `Ponte P&L (${data.summary.currency || 'Moeda Nativa'})`,
      headline: `Descontos representam ${erosionPct.toFixed(1)}% da receita bruta`,
      detail: `Retenção líquida de ${fmtMoney(data.summary.netRevenue, data.summary.currency)} em ${Math.round(
        data.summary.completedOrders
      ).toLocaleString('pt-BR')} pedidos concluídos.`,
      tone: erosionPct <= 12 ? 'positive' : 'warning',
    });
  }

  if (topOrders && totalOrders > 0) {
    const share = (topOrders.orders / totalOrders) * 100;
    insights.push({
      id: 'volume-concentration',
      label: 'Concentração de Carteira',
      headline: `${topOrders.country} responde por ${share.toFixed(1)}% dos pedidos`,
      detail: `${Math.round(topOrders.orders).toLocaleString('pt-BR')} de ${Math.round(
        totalOrders
      ).toLocaleString('pt-BR')} emissões concluídas • Ticket médio ${fmtMoney(
        topOrders.avgTicket,
        topOrders.currency
      )}.`,
      tone: 'info',
    });
  }

  if (data.parity) {
    insights.push({
      id: 'governance-proof',
      label: 'Governança & Paridade',
      headline: data.parity.passed
        ? `Paridade validada (${data.parity.comparisonsCount ?? 0} comparações)`
        : 'Atenção: prova de paridade requer renovação',
      detail: `Divergência máxima registrada: ${
        typeof data.parity.maxDiffPct === 'number' ? `${data.parity.maxDiffPct.toFixed(2)}%` : 'N/A'
      } • Nenhuma soma de moedas mistas sem câmbio.`,
      tone: data.parity.passed ? 'positive' : 'warning',
    });
  }

  return insights;
}
