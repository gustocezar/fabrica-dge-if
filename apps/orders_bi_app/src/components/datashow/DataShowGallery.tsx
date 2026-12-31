import { useMemo, useState, type FormEvent } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clapperboard,
  Play,
  Send,
  Sparkles,
  Wand2,
} from 'lucide-react';
import {
  AGENTIC_QUICK_PROMPTS,
  DATA_SHOW_MODELS,
  resolveAgenticDataShow,
  type AgenticRoutingResult,
  type DataShowCategory,
  type DataShowComplexity,
  type DataShowModel,
  type DataShowModelId,
} from './dataShowCatalog';

type DataShowGalleryProps = {
  activeModelId: DataShowModelId;
  onSelectModel: (modelId: DataShowModelId, agenticMeta?: AgenticRoutingResult | null) => void;
  agenticResult: AgenticRoutingResult | null;
};

const CATEGORIES: Array<'Todos' | DataShowCategory> = [
  'Todos',
  'Executivo',
  'Finanças / P&L',
  'Seguros & Atuarial',
  'Operacional',
  'Agêntico / IA',
  'Auditoria & Risco',
];

const COMPLEXITIES: Array<'Todas' | DataShowComplexity> = [
  'Todas',
  'Simples',
  'Intermediário',
  'Avançado',
  'Dinâmico',
];

function MiniPreviewArt({ kind, accent }: { kind: DataShowModel['previewKind']; accent: string }) {
  if (kind === 'waterfall') {
    return (
      <svg viewBox="0 0 120 44" className="ds-mini-svg" aria-hidden="true">
        <rect x="8" y="8" width="22" height="30" rx="4" fill={accent} opacity="0.88" />
        <rect x="42" y="14" width="22" height="10" rx="4" fill="#f87171" opacity="0.9" />
        <rect x="76" y="18" width="22" height="20" rx="4" fill="#38bdf8" opacity="0.92" />
        <line x1="30" y1="14" x2="42" y2="14" stroke="currentColor" strokeDasharray="2 2" opacity="0.45" />
        <line x1="64" y1="24" x2="76" y2="24" stroke="currentColor" strokeDasharray="2 2" opacity="0.45" />
      </svg>
    );
  }
  if (kind === 'funnel') {
    return (
      <svg viewBox="0 0 120 44" className="ds-mini-svg" aria-hidden="true">
        <polygon points="10,6 110,6 96,17 24,17" fill={accent} opacity="0.92" />
        <polygon points="24,19 96,19 84,29 36,29" fill="#38bdf8" opacity="0.82" />
        <polygon points="36,31 84,31 74,40 46,40" fill="#34d399" opacity="0.85" />
      </svg>
    );
  }
  if (kind === 'scatter') {
    return (
      <svg viewBox="0 0 120 44" className="ds-mini-svg" aria-hidden="true">
        <circle cx="26" cy="28" r="7" fill={accent} opacity="0.85" />
        <circle cx="58" cy="18" r="10" fill="#38bdf8" opacity="0.82" />
        <circle cx="92" cy="14" r="6" fill="#34d399" opacity="0.9" />
        <circle cx="80" cy="30" r="4.5" fill="#a78bfa" opacity="0.85" />
      </svg>
    );
  }
  if (kind === 'agentic') {
    return (
      <svg viewBox="0 0 120 44" className="ds-mini-svg" aria-hidden="true">
        <path
          d="M10 34 C 30 12, 48 30, 68 16 S 96 10, 112 14"
          fill="none"
          stroke={accent}
          strokeWidth="3"
          strokeLinecap="round"
        />
        <circle cx="38" cy="22" r="4" fill="#a78bfa" />
        <circle cx="68" cy="16" r="5" fill="#34d399" />
        <circle cx="106" cy="13" r="4" fill={accent} />
      </svg>
    );
  }
  if (kind === 'audit') {
    return (
      <svg viewBox="0 0 120 44" className="ds-mini-svg" aria-hidden="true">
        <rect x="8" y="8" width="104" height="7" rx="3" fill={accent} opacity="0.7" />
        <rect x="8" y="19" width="76" height="6" rx="3" fill="#34d399" opacity="0.8" />
        <rect x="8" y="29" width="90" height="6" rx="3" fill="#94a3b8" opacity="0.55" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 120 44" className="ds-mini-svg" aria-hidden="true">
      <rect x="12" y="20" width="16" height="18" rx="4" fill={accent} opacity="0.85" />
      <rect x="38" y="12" width="16" height="26" rx="4" fill="#2563eb" opacity="0.9" />
      <rect x="64" y="16" width="16" height="22" rx="4" fill={accent} opacity="0.75" />
      <polyline
        points="20,16 46,9 72,13 102,7"
        fill="none"
        stroke="#34d399"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function DataShowGallery({
  activeModelId,
  onSelectModel,
  agenticResult,
}: DataShowGalleryProps) {
  const [selectedCategory, setSelectedCategory] = useState<'Todos' | DataShowCategory>('Todos');
  const [selectedComplexity, setSelectedComplexity] = useState<'Todas' | DataShowComplexity>('Todas');
  const [prompt, setPrompt] = useState('');
  const [collapsed, setCollapsed] = useState(false);

  const activeModel = useMemo(
    () => DATA_SHOW_MODELS.find((m) => m.id === activeModelId) || DATA_SHOW_MODELS[0],
    [activeModelId]
  );

  const visibleModels = useMemo(() => {
    return DATA_SHOW_MODELS.filter((m) => {
      if (selectedCategory !== 'Todos' && m.category !== selectedCategory) return false;
      if (selectedComplexity !== 'Todas' && m.complexity !== selectedComplexity) return false;
      return true;
    });
  }, [selectedCategory, selectedComplexity]);

  const applyAgenticPrompt = (text: string) => {
    const clean = text.trim();
    if (!clean) return;
    setPrompt(clean);
    const routed = resolveAgenticDataShow(clean);
    setSelectedCategory('Todos');
    setSelectedComplexity('Todas');
    onSelectModel(routed.modelId, routed);
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    applyAgenticPrompt(prompt);
  };

  return (
    <section className="panel datashow-shell" aria-label="Data Show — Vitrine de Modelos Financeiros e de Seguros">
      <div className="ds-header">
        <div>
          <div className="ds-kicker">
            <Clapperboard size={14} />
            <span>DATA SHOW • NETFLIX DE MODELOS ANALÍTICOS (FINANÇAS &amp; SEGUROS)</span>
          </div>
          <h2>Escolha sua lente executiva, financeira ou de seguros sobre os mesmos dados governados</h2>
          <p className="panel-sub">
            Troque de visualização instantaneamente (do simples C-Level ao avançado atuarial/auditoria) com Apache ECharts +
            Framer Motion — 100% conectado à Unity Catalog Metric View, sem misturar moedas.
          </p>
        </div>

        <div className="ds-header-actions">
          <span className="ds-now-playing">
            <Play size={12} fill="currentColor" />
            <span>Em Exibição: {activeModel.name}</span>
          </span>
          <button
            type="button"
            className="btn icon-btn"
            onClick={() => setCollapsed((c) => !c)}
            aria-expanded={!collapsed}
          >
            {collapsed ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
            <span>{collapsed ? `Abrir Data Show (${DATA_SHOW_MODELS.length})` : 'Recolher Vitrine'}</span>
          </button>
        </div>
      </div>

      <AnimatePresence initial={false}>
        {!collapsed && (
          <motion.div
            key="datashow-body"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.25, ease: 'easeOut' }}
            style={{ overflow: 'hidden' }}
          >
            <form className="ds-agentic-bar" onSubmit={handleSubmit}>
              <div className="ds-agentic-input-wrap">
                <Wand2 size={16} className="ds-wand-icon" />
                <input
                  type="text"
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="Peça ao Data Show Agêntico (ex.: 'Ponte P&L de descontos', 'Funil de subscrição e risco', 'Outliers operacionais')..."
                  aria-label="Solicitação em linguagem natural para o Data Show Agêntico"
                />
                <button type="submit" className="btn primary icon-btn">
                  <Send size={13} />
                  <span>Aplicar Visão</span>
                </button>
              </div>
              <div className="ds-prompt-chips" role="list" aria-label="Sugestões rápidas do Data Show">
                <span className="ds-chips-label">
                  <Sparkles size={12} /> Sugestões:
                </span>
                {AGENTIC_QUICK_PROMPTS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    className="ds-chip"
                    onClick={() => applyAgenticPrompt(q)}
                  >
                    {q}
                  </button>
                ))}
              </div>
              {agenticResult && (
                <motion.div
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="ds-agentic-rationale"
                  role="status"
                >
                  <Sparkles size={14} />
                  <span>
                    <strong>Roteador Data Show:</strong> {agenticResult.rationale}
                  </span>
                </motion.div>
              )}
            </form>

            <div className="ds-filters-row">
              <div className="ds-pill-group" role="group" aria-label="Filtrar Data Show por nicho">
                {CATEGORIES.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    className={`ds-pill ${selectedCategory === cat ? 'active' : ''}`}
                    onClick={() => setSelectedCategory(cat)}
                  >
                    {cat}
                  </button>
                ))}
              </div>
              <div className="ds-pill-group" role="group" aria-label="Filtrar Data Show por complexidade">
                {COMPLEXITIES.map((cmp) => (
                  <button
                    key={cmp}
                    type="button"
                    className={`ds-pill subtle ${selectedComplexity === cmp ? 'active' : ''}`}
                    onClick={() => setSelectedComplexity(cmp)}
                  >
                    {cmp}
                  </button>
                ))}
              </div>
            </div>

            <div className="ds-shelf-grid">
              {visibleModels.map((model, idx) => {
                const isActive = model.id === activeModelId;
                return (
                  <motion.button
                    key={model.id}
                    type="button"
                    layout
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.24, delay: idx * 0.04 }}
                    whileHover={{ y: -4 }}
                    whileTap={{ scale: 0.99 }}
                    className={`ds-card ${isActive ? 'active' : ''}`}
                    onClick={() => onSelectModel(model.id, null)}
                    aria-pressed={isActive}
                  >
                    <div className="ds-card-banner" style={{ background: model.gradient }}>
                      <div className="ds-card-badges">
                        <span className="ds-cat-badge">{model.category}</span>
                        <span className="ds-cmp-badge">{model.complexity}</span>
                      </div>
                      <MiniPreviewArt kind={model.previewKind} accent={model.accent} />
                    </div>
                    <div className="ds-card-body">
                      <div className="ds-card-title-row">
                        <h3>{model.name}</h3>
                        {isActive && (
                          <span className="ds-playing-pill">
                            <CheckCircle2 size={12} /> Em Exibição
                          </span>
                        )}
                      </div>
                      <p className="ds-card-tagline">{model.tagline}</p>
                      <div className="ds-visual-tags">
                        {model.visuals.map((v) => (
                          <span key={v} className="ds-vtag">
                            {v}
                          </span>
                        ))}
                      </div>
                      <div className="ds-card-foot">
                        <span>{model.audience}</span>
                        <span>{model.engine}</span>
                      </div>
                    </div>
                  </motion.button>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
