import { useEffect, useState } from 'react';

type FileEntry = { name: string; path: string; size: number; mtime: string };

type Snapshot = {
  generatedAt: string;
  repoRoot: string;
  framework: string;
  graph: {
    demands?: Array<{ id: string; title: string; status?: string }>;
    requirements?: Array<{ id: string; statement: string }>;
    nodes?: Array<{ id: string; title: string; status: string; track?: string }>;
    gaps?: Array<{ id: string; question: string; severity?: string; status?: string }>;
  };
  intentwise: {
    drafts: FileEntry[];
    ready: FileEntry[];
    active: FileEntry[];
    completed: FileEntry[];
  };
  whyloom: {
    initialized: boolean;
    indexed: boolean;
    decisions: FileEntry[];
    constraints: FileEntry[];
  };
  rawNotes: FileEntry[];
  archSnapshots: string[];
  databricks: {
    hasBundle: boolean;
    hasAzurePipelines?: boolean;
    hasFinOpsBudget?: boolean;
    contracts: FileEntry[];
    resources: FileEntry[];
  };
  embeds: {
    dgeViewer: boolean;
    whyloomMap: boolean;
    archflow: boolean;
  };
};

type ActionResult = {
  ok: boolean;
  code: number;
  durationMs: number;
  stdout: string;
  stderr: string;
};

type TabId = 'phase1' | 'phase2' | 'phase3' | 'phase4' | 'visuals';

function PromptRow({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="prompt-box">
      <span>{text}</span>
      <button
        className="btn"
        onClick={() => {
          navigator.clipboard?.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
      >
        {copied ? 'Copiado!' : 'Copiar'}
      </button>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState<TabId>('phase1');
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [loading, setLoading] = useState(false);
  const [actionOut, setActionOut] = useState<{ label: string; res: ActionResult } | null>(null);
  const [filePreview, setFilePreview] = useState<{ path: string; content: string } | null>(null);

  // Form states
  const [noteTitle, setNoteTitle] = useState('');
  const [noteContent, setNoteContent] = useState('');
  const [contextQuery, setContextQuery] = useState('orders medallion revenue pii');
  const [impactTarget, setImpactTarget] = useState('src/databricks_factory/transformations/orders_medallion.py');
  const [embedKind, setEmbedKind] = useState<'dge-viewer' | 'whyloom-map' | 'archflow'>('dge-viewer');

  async function refresh() {
    const r = await fetch('/api/snapshot');
    const data = await r.json();
    setSnapshot(data);
  }

  useEffect(() => {
    refresh();
  }, []);

  async function runAction(action: string, label: string, param?: string) {
    setLoading(true);
    try {
      const r = await fetch('/api/actions/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, param }),
      });
      const res: ActionResult = await r.json();
      setActionOut({ label, res });
      await refresh();
    } finally {
      setLoading(false);
    }
  }

  async function createRawNote() {
    if (!noteTitle.trim()) return;
    setLoading(true);
    try {
      await fetch('/api/raw-note', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: noteTitle, content: noteContent }),
      });
      setNoteTitle('');
      setNoteContent('');
      await refresh();
    } finally {
      setLoading(false);
    }
  }

  async function openFile(path: string) {
    const r = await fetch(`/api/file?path=${encodeURIComponent(path)}`);
    if (r.ok) {
      setFilePreview(await r.json());
    }
  }

  const demands = snapshot?.graph?.demands || [];
  const nodes = snapshot?.graph?.nodes || [];
  const doneNodes = nodes.filter((n) => n.status === 'done').length;

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <h1>COCKPIT DGE-IF</h1>
          <p>Fábrica Agêntica • Databricks</p>
        </div>

        <nav className="nav">
          <button className={tab === 'phase1' ? 'active' : ''} onClick={() => setTab('phase1')}>
            <span>1. Intenção & Impacto</span>
            <span className="pill">{snapshot?.rawNotes.length ?? 0}</span>
          </button>
          <button className={tab === 'phase2' ? 'active' : ''} onClick={() => setTab('phase2')}>
            <span>2. Deliberação & Grafo</span>
            <span className="pill">{demands.length} DEM</span>
          </button>
          <button className={tab === 'phase3' ? 'active' : ''} onClick={() => setTab('phase3')}>
            <span>3. Provas L1–L3 & Memória</span>
            <span className="pill">{doneNodes}/{nodes.length}</span>
          </button>
          <button className={tab === 'phase4' ? 'active' : ''} onClick={() => setTab('phase4')}>
            <span>4. Arquitetura & Brief</span>
            <span className="pill">{snapshot?.archSnapshots.length ?? 0}</span>
          </button>
          <button className={tab === 'visuals' ? 'active' : ''} onClick={() => setTab('visuals')}>
            <span>Visuais Unificados</span>
            <span className="pill ok">HTML</span>
          </button>
        </nav>

        <div className="card">
          <h3>Saúde da Fábrica</h3>
          <div className="muted">DGE Graph: {snapshot ? 'Ativo' : '...'}</div>
          <div className="muted">Whyloom Index: {snapshot?.whyloom.indexed ? 'OK' : 'Pendente'}</div>
          <div className="muted">DABs Bundle: {snapshot?.databricks.hasBundle ? 'databricks.yml' : 'Ausente'}</div>
          <div className="btn-row" style={{ marginTop: 10 }}>
            <button className="btn primary" disabled={loading} onClick={refresh}>Atualizar</button>
            <button className="btn" disabled={loading} onClick={() => runAction('whyloom-doctor', 'Whyloom Doctor')}>Doctor</button>
          </div>
        </div>
      </aside>

      <main className="main">
        <div className="header">
          <div>
            <h2>Esteira Guiada DGE-IF para Projetos de Dados (Databricks)</h2>
            <small>Fonte única da verdade: Git (`graph.json`, `.intentwise/`, `.whyloom/`, `databricks.yml`)</small>
          </div>
          <div className="btn-row">
            <button className="btn" disabled={loading} onClick={() => runAction('dge-validate', 'DGE Validate')}>Validar Grafo</button>
            <button className="btn" disabled={loading} onClick={() => runAction('pytest', 'Pytest L2')}>Rodar Pytest (L2)</button>
            <button className="btn primary" disabled={loading} onClick={() => runAction('dq-gate', 'Data Quality Gate')}>Rodar DQ Gate</button>
            <button className="btn primary" disabled={loading} onClick={() => runAction('finops-gate', 'FinOps Gate')}>Rodar FinOps Gate</button>
          </div>
        </div>

        <div className="grid-4">
          <div className="card">
            <h3>Intentwise</h3>
            <div className="metric">{snapshot?.intentwise.ready.length ?? 0} ready</div>
            <div className="muted">
              {snapshot?.intentwise.drafts.length ?? 0} drafts • {snapshot?.intentwise.active.length ?? 0} active • {snapshot?.intentwise.completed.length ?? 0} done
            </div>
          </div>
          <div className="card">
            <h3>Delivery Graph</h3>
            <div className="metric">{doneNodes}/{nodes.length} nós</div>
            <div className="muted">{demands.length} demandas • {(snapshot?.graph?.gaps || []).length} gaps</div>
          </div>
          <div className="card">
            <h3>Whyloom</h3>
            <div className="metric">{snapshot?.whyloom.decisions.length ?? 0} decisões</div>
            <div className="muted">{snapshot?.whyloom.constraints.length ?? 0} restrições • {snapshot?.whyloom.indexed ? 'Indexado' : 'Sem índice'}</div>
          </div>
          <div className="card">
            <h3>Databricks DABs</h3>
            <div className="metric">{snapshot?.databricks.resources.length ?? 0} recursos</div>
            <div className="muted">{snapshot?.databricks.contracts.length ?? 0} contratos de dados YAML</div>
          </div>
        </div>

        {tab === 'phase1' && (
          <div className="grid-2">
            <div className="card">
              <h3>1A. Nova Nota de Negócio (`docs/raw_notes/`)</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <input
                  placeholder="Ex.: DEM-002-churn-features-gold"
                  value={noteTitle}
                  onChange={(e) => setNoteTitle(e.target.value)}
                />
                <textarea
                  placeholder="Descreva objetivo de negócio, tabelas Bronze/Silver/Gold, regras de qualidade e SLA..."
                  value={noteContent}
                  onChange={(e) => setNoteContent(e.target.value)}
                />
                <button className="btn primary" disabled={loading} onClick={createRawNote}>
                  Salvar Nota Bruta no Git
                </button>
              </div>
              <h3 style={{ marginTop: 18 }}>Notas Existentes</h3>
              <ul className="list">
                {(snapshot?.rawNotes || []).map((f) => (
                  <li key={f.path}>
                    <span>{f.name}</span>
                    <button className="btn" onClick={() => openFile(f.path)}>Inspecionar</button>
                  </li>
                ))}
              </ul>
            </div>

            <div className="card">
              <h3>1B. Consulta de Contexto & Impacto (Whyloom)</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <input value={contextQuery} onChange={(e) => setContextQuery(e.target.value)} />
                <button className="btn" disabled={loading} onClick={() => runAction('whyloom-context', 'Whyloom Context', contextQuery)}>
                  Consultar `whyloom context`
                </button>
                <input value={impactTarget} onChange={(e) => setImpactTarget(e.target.value)} />
                <button className="btn" disabled={loading} onClick={() => runAction('whyloom-impact', 'Whyloom Impact', impactTarget)}>
                  Calcular Raio de Impacto (`whyloom impact`)
                </button>
              </div>
              <h3 style={{ marginTop: 18 }}>Prompts Oficiais — Fase 1 (Intentwise)</h3>
              <PromptRow text="Use a skill /intentwise para analisar docs/raw_notes/DEM-001-medallion-orders.md e gerar o contrato em .intentwise/drafts/" />
              <PromptRow text="Approve this contract, but defer implementation." />
            </div>
          </div>
        )}

        {tab === 'phase2' && (
          <div className="grid-2">
            <div className="card">
              <h3>2A. Deliberação & Maestro do Grafo</h3>
              <PromptRow text="/ultrathink Avaliar trade-offs Databricks Serverless SDP vs Jobs para a demanda atual: 3+ opções, matriz e ADR." />
              <PromptRow text="/dge-deliver" />
              <PromptRow text="/dge-execute-graph" />
              <div className="btn-row" style={{ marginTop: 12 }}>
                <button className="btn primary" disabled={loading} onClick={() => runAction('dge-status', 'DGE Status')}>Atualizar Status & Viewer</button>
                <button className="btn" disabled={loading} onClick={() => runAction('dge-validate', 'DGE Validate')}>Validar Schema & Ciclos</button>
              </div>
            </div>
            <div className="card">
              <h3>2B. Contratos de Dados & Recursos Databricks</h3>
              <ul className="list">
                {(snapshot?.databricks.contracts || []).map((f) => (
                  <li key={f.path}>
                    <span>Contrato: {f.name}</span>
                    <button className="btn" onClick={() => openFile(f.path)}>Ver YAML</button>
                  </li>
                ))}
                {(snapshot?.databricks.resources || []).map((f) => (
                  <li key={f.path}>
                    <span>DABs: {f.name}</span>
                    <button className="btn" onClick={() => openFile(f.path)}>Ver YAML</button>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {tab === 'phase3' && (
          <div className="grid-2">
            <div className="card">
              <h3>3A. Provas Físicas L1–L3 (Databricks & Qualidade)</h3>
              <div className="btn-row">
                <button className="btn primary" disabled={loading} onClick={() => runAction('pytest', 'L2 Pytest')}>L2: Pytest Medallion</button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('dq-gate', 'L2/L3 DQ Gate')}>L2/L3: DQ Contract Gate</button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('finops-gate', 'FinOps Gate')}>FinOps: Serverless & Budget</button>
                <button className="btn" disabled={loading} onClick={() => runAction('ado-sync', 'Azure DevOps Sync (Dry-Run)')}>Azure DevOps: Sync Dry-Run</button>
                <button className="btn" disabled={loading} onClick={() => runAction('secrets-scan', 'Secrets Scanner')}>Segurança: Scan Segredos</button>
                <button className="btn" disabled={loading} onClick={() => runAction('dabs-validate', 'L1 DABs Validate')}>L1: DABs Validate</button>
                <button className="btn" disabled={loading} onClick={() => runAction('whyloom-index', 'Whyloom Re-index')}>Reindexar Whyloom</button>
              </div>
              <div style={{ marginTop: 12 }} className="muted">
                DevOps CI/CD: {snapshot?.databricks.hasAzurePipelines ? 'azure-pipelines.yml + GitHub Actions' : 'Não configurado'} • FinOps Policy: {snapshot?.databricks.hasFinOpsBudget ? 'finops_budget.yaml' : 'Ausente'}
              </div>
            </div>
            <div className="card">
              <h3>3B. Auditoria, Rationale & Outcome Brief</h3>
              <PromptRow text="/dge-review" />
              <PromptRow text="/dge-compound" />
              <PromptRow text="Feche esta entrega com um Outcome Brief (/outcome-brief) citando provas [direct/pass]." />
            </div>
          </div>
        )}

        {tab === 'phase4' && (
          <div className="grid-2">
            <div className="card">
              <h3>4A. Visualização Medallion & Versionamento Rígido</h3>
              <PromptRow text="/archflow-walkthrough" />
              <PromptRow text="/archflow-slides" />
              <PromptRow text="./scripts/archive-delivery.sh DEM-001 walkthrough" />
              <div className="btn-row" style={{ marginTop: 10 }}>
                <button className="btn primary" disabled={loading} onClick={() => runAction('whyloom-map', 'Gerar Mapa Whyloom')}>
                  Atualizar Mapa Whyloom HTML
                </button>
              </div>
            </div>
            <div className="card">
              <h3>4B. Snapshots Versionados (`docs/architecture/`)</h3>
              <ul className="list">
                {(snapshot?.archSnapshots || []).map((s) => (
                  <li key={s}><span>{s}</span><span className="pill ok">arquivado</span></li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {tab === 'visuals' && (
          <div className="card">
            <div className="header" style={{ marginBottom: 12 }}>
              <h3>Visuais Unificados do Repositório</h3>
              <div className="btn-row">
                <button className={embedKind === 'dge-viewer' ? 'btn primary' : 'btn'} onClick={() => setEmbedKind('dge-viewer')}>
                  Delivery Graph Viewer
                </button>
                <button className={embedKind === 'whyloom-map' ? 'btn primary' : 'btn'} onClick={() => setEmbedKind('whyloom-map')}>
                  Whyloom Map
                </button>
                <button className={embedKind === 'archflow' ? 'btn primary' : 'btn'} onClick={() => setEmbedKind('archflow')}>
                  Archflow Medallion
                </button>
              </div>
            </div>
            <iframe className="embed-frame" src={`/api/embed/${embedKind}`} title={embedKind} />
          </div>
        )}

        {filePreview && (
          <div className="card">
            <div className="header" style={{ marginBottom: 8 }}>
              <h3>Visualizador: {filePreview.path}</h3>
              <button className="btn" onClick={() => setFilePreview(null)}>Fechar</button>
            </div>
            <pre className="terminal">{filePreview.content}</pre>
          </div>
        )}

        {actionOut && (
          <div className="card">
            <div className="header" style={{ marginBottom: 8 }}>
              <h3>
                Saída: {actionOut.label}{' '}
                <span className={`pill ${actionOut.res.ok ? 'ok' : 'warn'}`}>
                  {actionOut.res.ok ? 'PASS' : `EXIT ${actionOut.res.code}`} • {actionOut.res.durationMs}ms
                </span>
              </h3>
              <button className="btn" onClick={() => setActionOut(null)}>Limpar</button>
            </div>
            <pre className="terminal">{actionOut.res.stdout || actionOut.res.stderr || '(sem saída)'}</pre>
          </div>
        )}
      </main>
    </div>
  );
}
